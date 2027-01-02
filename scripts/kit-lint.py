#!/usr/bin/env python3
"""Kit lint (no model, seconds). Usage: kit-lint.py [kit-dir]
- every relative Markdown link in a skill (SKILL.md and references/) points at a file that exists
- each SKILL.md has front matter with name == its folder and a description that says when to use it
- docs/reference/skills.yaml lists exactly the skill folders, each with a numeric prompt_budget
- the .cursor, .claude and plugin copies of each skill have the same files
- a Python entry point that imports a local helper sets sys.dont_write_bytecode = True
  after import sys and before that import (1.121.1)
- every SKILL.md points at crav1-docs/reference/run-ending.md, unless the skill is in RUN_ENDING_EXEMPT (1.122.0)
- no skill file has a Next: instruction that names more than one step to run now (1.122.0)
- no question card offers an Edits option, a Change some option, an Other name option, or an option that says to type under Other (1.130.0)
- a documented kit-script command includes the script's required arguments and does not hardcode python3 alone (1.144.0)
"""
import ast, glob, os, re, subprocess, sys
sys.dont_write_bytecode = True

# Calls that load a .py file. Bytecode is written when that file is executed.
LOADERS = {"spec_from_file_location", "spec_from_loader", "SourceFileLoader", "SourcelessFileLoader", "exec_module"}
DYNAMIC = {"import_module", "__import__"}


def _call_name(node):
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _local_import_lines(path):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    tree = ast.parse(text, filename=path)
    folder = os.path.dirname(path)
    siblings = set()
    for name in os.listdir(folder):
        if name == os.path.basename(path):
            continue
        if name.endswith(".py"):
            siblings.add(name[:-3])
        elif os.path.isfile(os.path.join(folder, name, "__init__.py")):
            siblings.add(name)
    lines = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in siblings:
                    lines.append(node.lineno)
        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                lines.append(node.lineno)
            elif node.module and node.module.split(".")[0] in siblings:
                lines.append(node.lineno)
        elif isinstance(node, ast.Call):
            name = _call_name(node)
            if name in LOADERS:
                lines.append(node.lineno)
            elif name in DYNAMIC and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                if node.args[0].value.split(".")[0] in siblings:
                    lines.append(node.lineno)
    return tree, lines


def _sys_import_line(tree):
    lines = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "sys" and (alias.asname or "sys") == "sys":
                    lines.append(node.lineno)
    return min(lines) if lines else None


def _flag_line(tree):
    lines = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Attribute) or target.attr != "dont_write_bytecode":
            continue
        if not isinstance(target.value, ast.Name) or target.value.id != "sys":
            continue
        if isinstance(node.value, ast.Constant) and node.value.value is True:
            lines.append(node.lineno)
    return min(lines) if lines else None


def bytecode_problem(path):
    """None when this script does not import a local module, or sets the flag in time."""
    try:
        tree, lines = _local_import_lines(path)
    except SyntaxError as exc:
        return f"cannot parse ({exc})"
    if not lines:
        return None
    first = min(lines)
    flag = _flag_line(tree)
    sys_line = _sys_import_line(tree)
    if flag is None or sys_line is None or not (sys_line < flag < first):
        return (
            f"imports a local module at line {first} without "
            "sys.dont_write_bytecode = True after import sys and before that import"
        )
    return None


def py_entry_points(kit):
    """Skill scripts in every install tree, plus kit scripts/*.py (not tests)."""
    roots = [
        os.path.join(kit, ".cursor", "skills", "crav1"),
        os.path.join(kit, ".claude", "skills"),
        os.path.join(kit, "plugins", "crav1", "skills"),
    ]
    found = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in ("crav1-docs", "__pycache__")]
            for name in filenames:
                if name.endswith(".py"):
                    found.append(os.path.join(dirpath, name))
    scripts = os.path.join(kit, "scripts")
    if os.path.isdir(scripts):
        for name in sorted(os.listdir(scripts)):
            if name.endswith(".py"):
                found.append(os.path.join(scripts, name))
    return found


# Skills that do not point at the shared run-ending rule. Empty on purpose.
# Add a folder name here only with the reason in the same comment.
RUN_ENDING_EXEMPT = set()
RUN_ENDING_REF = "run-ending.md"
CMD = re.compile(r"/crav1-[a-z0-9-]+")


def _indent(line):
    return len(line) - len(line.lstrip(" "))


def _next_spans(text):
    """Each Next: instruction, plus lines indented under it.

    A deeper bullet is part of that instruction (a Next: heading with several
    steps). A sibling line is the next instruction or ordinary text.
    """
    lines = text.splitlines()
    spans = []
    i = 0
    while i < len(lines):
        if "Next:" in lines[i]:
            base = _indent(lines[i])
            start = lines[i].index("Next:")
            block = [lines[i][start:]]
            j = i + 1
            while j < len(lines):
                nxt = lines[j]
                stripped = nxt.strip()
                if stripped == "" or stripped.startswith("#"):
                    break
                if stripped.startswith(("Waiting:", "Uncommitted:", "Source:", "Ready:")):
                    break
                if _indent(nxt) <= base:
                    break
                block.append(nxt)
                j += 1
            spans.append((i + 1, "\n".join(block)))
            i = j
        else:
            i += 1
    return spans


def next_step_problems(path, text):
    """A Next: instruction that names more than one distinct kit command.

    Since 1.143.0 a ready Next line may also name /crav1-build-tasks in the
    sentence "builds one task without the walk". That names the alternative,
    not a second step. See docs/reference/run-ending.md.
    """
    out = []
    for lineno, block in _next_spans(text):
        cmds = list(dict.fromkeys(CMD.findall(block)))
        if "builds one task without the walk" in block and "/crav1-build-walk" in cmds:
            cmds = [cmd for cmd in cmds if cmd != "/crav1-build-tasks"]
        if len(cmds) > 1:
            out.append(
                f"{path}:{lineno}: Next: names {len(cmds)} steps ({', '.join(cmds)}); "
                "one Next line names one step"
            )
    return out


def run_ending_problems(kit):
    """Every SKILL.md cites the shared rule, and no skill file lists two steps as Next."""
    root = os.path.join(kit, ".cursor", "skills", "crav1")
    out = []
    if not os.path.isdir(root):
        return [f"{root}: missing"]
    for name in sorted(os.listdir(root)):
        skill = os.path.join(root, name)
        skill_md = os.path.join(skill, "SKILL.md")
        if not os.path.isfile(skill_md):
            continue
        if name in RUN_ENDING_EXEMPT:
            continue
        with open(skill_md, encoding="utf-8") as fh:
            text = fh.read()
        if RUN_ENDING_REF not in text:
            out.append(f"{name}: SKILL.md does not reference {RUN_ENDING_REF} (or add it to RUN_ENDING_EXEMPT with a reason)")
        for dirpath, dirnames, filenames in os.walk(skill):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for fn in filenames:
                if not fn.endswith(".md"):
                    continue
                path = os.path.join(dirpath, fn)
                with open(path, encoding="utf-8") as fh:
                    body = fh.read()
                rel = os.path.relpath(path, kit)
                out.extend(next_step_problems(rel, body))
    return out


# A question-card option that only tells the user to type somewhere else (1.130.0).
# "There is no Edits option" and "Do not add an Edits option" are the rule, not an offer.
DEAD_REPLY = re.compile(r"(?i)reply with (?:your )?edits")
DEAD_CHOOSE = re.compile(r"(?i)choose this, then type")
DEAD_UNDER = re.compile(r"(?i)type(?: your [\w' -]{0,48}| [\w' -]{1,24})? under other")
DEAD_EDITS = re.compile(
    r"(?i)(?:^|\s)(?:[-*]|\d+\.)\s+(?:\*\*)?`?Edits`?\b|\*\*Edits\*\*|offer(?:s|ed)?\s+(?:an\s+)?`?Edits`?\b"
)
DEAD_EDITS_OK = re.compile(r"(?i)(?:there is )?no `?Edits`?|do not add an? `?Edits`?")
DEAD_CHANGE_SOME = re.compile(r"(?m)^\s*\d+\.\s+\*\*Change some")
DEAD_OTHER_NAME = re.compile(r"\*\*Other name\*\*")
# A choice word the card tells the user to type (none, skip, all) instead of offering it (1.130.0).
DEAD_TYPED = re.compile(r"(?i)\btype\s+(?:none|skip|all)\b")
DEAD_TYPED_OK = re.compile(r"(?i)\b(?:do not|never|not)\b")


def dead_card_hits(text):
    """Lines that tell an agent to offer a dead Edits / type-under-Other option."""
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        if DEAD_REPLY.search(line):
            hits.append((i, "reply with edits"))
        if DEAD_CHOOSE.search(line):
            hits.append((i, "choose this, then type"))
        if DEAD_UNDER.search(line):
            hits.append((i, "type under Other"))
        if DEAD_EDITS.search(line) and not DEAD_EDITS_OK.search(line):
            hits.append((i, "Edits option"))
        if DEAD_CHANGE_SOME.search(line):
            hits.append((i, "Change some option"))
        if DEAD_OTHER_NAME.search(line):
            hits.append((i, "Other name option"))
        if DEAD_TYPED.search(line) and not DEAD_TYPED_OK.search(line):
            hits.append((i, "typed choice"))
    return hits


def _card_sources(kit):
    roots = [
        os.path.join(kit, ".cursor", "skills", "crav1"),
        os.path.join(kit, ".cursor", "rules"),
        os.path.join(kit, "docs"),
    ]
    found = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in ("crav1-docs", "__pycache__")]
            for name in filenames:
                if not name.endswith(".md"):
                    continue
                if name == "CHANGELOG.md":
                    continue
                found.append(os.path.join(dirpath, name))
    rule = os.path.join(kit, ".cursor", "rules", "crav1.mdc")
    if os.path.isfile(rule):
        found.append(rule)
    return found


def dead_card_problems(kit):
    out = []
    for path in sorted(set(_card_sources(kit))):
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        for lineno, why in dead_card_hits(text):
            out.append(f"{os.path.relpath(path, kit)}:{lineno}: question card offers a dead option ({why})")
    return out


# A ready-check ending has one Run next block at the top and no Next: line of
# its own (1.153.0). A skill file must not tell the agent to write a Next line
# after the Waiting or Held lines, or give a `Next: /crav1-build-walk` example
# for that ending (1.154.0).
STRAY_NEXT_AFTER = re.compile(
    r"(?i)\bNext:?\s+lines?\b[^.\n]{0,80}?\b(?:stays?|follows?|comes?|goes|is printed|are printed)\b"
    r"[^.\n]{0,40}?\bafter\b[^.\n]{0,40}?\b(?:Waiting|Held)\b"
)
STRAY_NEXT_WALK = re.compile(r"Next:\s*/crav1-build-walk\b")
STRAY_NEXT_OK = re.compile(r"(?i)\b(?:never|do not|don't|no)\b[^.\n]{0,40}Next")


# The ready-check skills, whose ending is the readiness script's Run next block.
READY_CHECK_SKILLS = ("crav1-tighten-and-plan-ready-to-build", "crav1-tasks-ready-to-build")


def stray_next_hits(text, ready_check=True):
    """Lines that tell the agent to write a Next line after Waiting (1.154.0)."""
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        if STRAY_NEXT_AFTER.search(line) and not STRAY_NEXT_OK.search(line):
            hits.append((i, "a Next line after the Waiting lines"))
        elif ready_check and STRAY_NEXT_WALK.search(line):
            hits.append((i, "a `Next: /crav1-build-walk` example"))
    return hits


def stray_next_problems(kit):
    root = os.path.join(kit, ".cursor", "skills", "crav1")
    out = []
    if not os.path.isdir(root):
        return out
    for name in sorted(os.listdir(root)):
        if name == "crav1-docs":
            continue
        skill = os.path.join(root, name)
        paths = [os.path.join(skill, "SKILL.md")]
        paths += glob.glob(os.path.join(skill, "references", "**", "*.md"), recursive=True)
        for path in paths:
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            # Since 1.157.0 no skill shows a `Next: /crav1-build-walk` example:
            # every walk ending, and a resume of one, is a Run next entry.
            for lineno, why in stray_next_hits(text, True):
                out.append(
                    f"{os.path.relpath(path, kit)}:{lineno}: tells the agent to write {why}; "
                    "the ending has one Run next block and no Next: line (1.153.0)"
                )
    return out


# Skills whose every ending is Run next or nothing (1.173.0). No line in
# their SKILL.md, references, or branches starts with `Next:` or shows a
# `Next: ...` example in a code span.
RUN_NEXT_ONLY_SKILLS = (
    "crav1-finalize-commit",
    # 1.176.0: the plan steps end with Run next too.
    "crav1-plan-from-spec",
    "crav1-tighten-plan",
    "crav1-review-plan",
    # 1.177.0: the four PR skills end with Run next too.
    "crav1-open-pr",
    "crav1-pr-status",
    "crav1-review-pr",
    "crav1-merge-pr",
    # 1.193.0: add-to-spec and the sweep end with Run next too.
    "crav1-add-to-spec",
    "crav1-update-specs-from-changes-and-prs",
)
NEXT_EXAMPLE = re.compile(r"`Next:\s*[^`]")


def run_next_only_hits(text):
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("Next:") or NEXT_EXAMPLE.search(line):
            hits.append(i)
    return hits


def run_next_only_problems(kit):
    root = os.path.join(kit, ".cursor", "skills", "crav1")
    out = []
    for name in RUN_NEXT_ONLY_SKILLS:
        skill = os.path.join(root, name)
        if not os.path.isdir(skill):
            continue
        for path in sorted(glob.glob(os.path.join(skill, "**", "*.md"), recursive=True)):
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            for lineno in run_next_only_hits(text):
                out.append(
                    f"{os.path.relpath(path, kit)}:{lineno}: a `Next:` line in a skill that ends with "
                    "Run next or nothing (1.173.0)"
                )
    return out


# Prose that tells a skill to print a Next: line (1.177.0). Script output is
# checked by the ending layout below; this catches reference prose such as
# "ends with one `Next:` line" or "print a Next: line" in a skill that ends
# with Run next, in the shared PR steps, and in the PR skills' scripts.
PROSE_NEXT = re.compile(
    r"(?i)\b(?:one|a|print|prints|printing|write|writes|ends?\s+with|then)\s+`?Next:?`?\s+lines?\b"
)
PROSE_NEXT_OK = re.compile(r"(?i)\b(?:never|no|not|nor|without)\b[^.\n]{0,40}$")
SCRIPT_NEXT = re.compile(r"""["'](?:[^"'\n]*\n)?Next:""")
PR_SKILLS = ("crav1-open-pr", "crav1-pr-status", "crav1-review-pr", "crav1-merge-pr")


def prose_next_hits(text):
    """Line numbers where prose tells the agent to print a Next: line."""
    hits = []
    for i, line in enumerate(str(text or "").splitlines(), 1):
        for m in PROSE_NEXT.finditer(line):
            if not PROSE_NEXT_OK.search(line[: m.start()]):
                hits.append(i)
                break
    return hits


def prose_next_problems(kit):
    root = os.path.join(kit, ".cursor", "skills", "crav1")
    out = []
    paths = [os.path.join(kit, "docs", "reference", "pr-common.md")]
    for name in RUN_NEXT_ONLY_SKILLS:
        paths += sorted(glob.glob(os.path.join(root, name, "**", "*.md"), recursive=True))
    for path in paths:
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        for lineno in prose_next_hits(text):
            out.append(f"{os.path.relpath(path, kit)}:{lineno}: tells the skill to print a `Next:` line; "
                       "this skill ends with Run next, the label above the command (1.177.0)")
    for name in PR_SKILLS:
        for path in sorted(glob.glob(os.path.join(root, name, "scripts", "*.py"))):
            with open(path, encoding="utf-8") as fh:
                for lineno, line in enumerate(fh, 1):
                    if SCRIPT_NEXT.search(line):
                        out.append(f"{os.path.relpath(path, kit)}:{lineno}: prints a `Next:` line; "
                                   "the PR skills end with Run next (1.177.0)")
    return out


# No `Next:` anywhere (1.193.0). Every skill file and every skill script is
# checked: a line that starts with `Next:`, a `Next: ...` example in a code
# span, or a script string that prints `Next:`. Files not moved to Run next
# yet are listed in scripts/next-line-baseline.tsv with their count; a file
# not listed, or a count above its baseline, fails. A count below the
# baseline fails too, so the baseline only shrinks.
NEXT_BASELINE = os.path.join("scripts", "next-line-baseline.tsv")
# A script line that only detects or strips a `Next:` line prints nothing.
NEXT_CHECK_OK = re.compile(r"""startswith\(\s*["']Next:|len\(\s*["']Next:|re\.(?:search|match)\(""")


def next_line_counts(kit):
    root = os.path.join(kit, ".cursor", "skills", "crav1")
    counts = {}
    if not os.path.isdir(root):
        return counts
    for name in sorted(os.listdir(root)):
        if name == "crav1-docs":
            continue
        skill = os.path.join(root, name)
        for path in sorted(glob.glob(os.path.join(skill, "**", "*"), recursive=True)):
            if not os.path.isfile(path) or "__pycache__" in path:
                continue
            rel = os.path.relpath(path, kit).replace(os.sep, "/")
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            if path.endswith(".md"):
                n = len(run_next_only_hits(text))
            elif path.endswith(".py"):
                n = sum(1 for line in text.splitlines() if SCRIPT_NEXT.search(line) and not NEXT_CHECK_OK.search(line))
            else:
                continue
            if n:
                counts[rel] = n
    return counts


def read_next_baseline(kit):
    path = os.path.join(kit, NEXT_BASELINE)
    base = {}
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if not line.strip() or line.startswith("#"):
                    continue
                rel, _, n = line.rstrip("\n").partition("\t")
                base[rel] = int(n)
    return base


def next_anywhere_problems(kit):
    counts = next_line_counts(kit)
    base = read_next_baseline(kit)
    out = []
    for rel, n in sorted(counts.items()):
        allowed = base.get(rel, 0)
        if n > allowed:
            out.append(f"{rel}: {n} `Next:` line(s), baseline {allowed}; end with Run next, the label above the command alone in its code span (1.193.0)")
    for rel, allowed in sorted(base.items()):
        n = counts.get(rel, 0)
        if n < allowed:
            out.append(f"{NEXT_BASELINE}: {rel} has {n} `Next:` line(s) now, below its baseline {allowed}; lower the baseline (1.193.0)")
    return out


# Ending layout (1.176.0). The ending scripts are run on sample states and
# every printed ending is checked: no line starts with `Next:`, and no
# lowercase line sits right under a command that is alone in its code span
# (the label goes above the command).
LONE_COMMAND = re.compile(r"^`[^`]+`$")


def layout_hits(text):
    """(line number, why) for a Next: line or a lowercase line under a command."""
    hits = []
    lines = str(text or "").splitlines()
    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("Next:"):
            hits.append((i, "a Next: line"))
        if LONE_COMMAND.match(stripped) and i < len(lines):
            below = lines[i].strip()
            if below and below[0].islower():
                hits.append((i + 1, "a lowercase line under a command"))
    return hits


def _load_script(path, name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def ending_samples(kit):
    """(where, text) for the endings the walk scripts print on sample states."""
    sk = os.path.join(kit, ".cursor", "skills", "crav1")
    out = []
    we = _load_script(os.path.join(sk, "crav1-tasks-ready-to-build", "scripts", "walk_ending.py"), "kit_lint_walk_ending")
    out.append(("walk_ending.run_entry", we.run_entry(["T3 Record the decision"], "feat/orders-api", slug="orders-api")))
    out.append(("walk_ending.branch_entry", we.branch_entry(["T3 Record the decision", "T5 Store the card"], "feat/orders-api", slug="orders-api")))
    for counts, first in (({}, False), ({"needs_verify": 1}, False), ({"blocked": 2}, True)):
        out.append(("walk_ending.not_ready_next", we.not_ready_next("orders-api", counts, first) or ""))
    out.append(("walk_ending.catch_up_block", we.catch_up_block("orders-api", ["T4"], [], 2, uncommitted=["plan.md"])))
    bw = _load_script(os.path.join(sk, "crav1-build-walk", "scripts", "build_walk.py"), "kit_lint_build_walk")
    task = [{"id": 3, "title": "Record the decision"}]
    for phase in ("build", "verify", "commit", "open-pr", "next-task", "done-all"):
        state = {"slug": "orders-api", "phase": phase, "branch": "feat/orders-api", "tasks": task, "spec_count": 2,
                 "ready_branches": [], "next_tasks": task, "next_branch": "feat/orders-api"}
        out.append((f"build_walk.next_for {phase}", bw.next_for(state)["ending"]))
    br = _load_script(os.path.join(sk, "crav1-build-walk", "scripts", "branch_run.py"), "kit_lint_branch_run")
    for stop, pr in (("merge", None), ("merge", 82), ({"kind": "question", "line": "T10 waits on an answer"}, 82)):
        state = {"slug": "orders-api", "branch": "feat/orders-cicd", "pr": pr, "stop": stop, "base": "develop"}
        out.append(("branch_run.ending", br.ending(state)["ending"]))
    pc = _load_script(os.path.join(sk, "crav1-plan-from-spec", "scripts", "plan_check.py"), "kit_lint_plan_check")
    for items, named in (([{"id": "P1", "issue": "x", "tag": "spec", "status": "open"}], True), ([], True), ([], False)):
        out.append(("plan_check.empty_queue_next", pc.empty_queue_next(items, named, False, "orders-api")))
    da = _load_script(os.path.join(sk, "crav1-design-architecture", "scripts", "design_run.py"), "kit_lint_design_run")
    for state in ({"phase": "design", "parked": True, "uncommitted": 4}, {"phase": "go-ahead", "uncommitted": 7},
                  {"phase": "merged", "slices": ["orders-api"]}, {"phase": "merged", "no_slice": True}):
        out.append((f"design_run.ending {state['phase']}", da.ending(dict(state, topic="orders-payment-retry"))))
    et = _load_script(os.path.join(sk, "crav1-explain-tech", "scripts", "explain_tech.py"), "kit_lint_explain_tech")
    for kw in ({}, {"deeper": True, "spec": "orders-api"}, {"not_in_spec": True}, {"saved": "docs/specs/orders-api/notes.md"}):
        out.append((f"explain_tech.ending {sorted(kw)}", et.ending("Service Bus", **kw)))
    return out


def ending_layout_problems(kit):
    out = []
    try:
        samples = ending_samples(kit)
    except Exception as exc:  # noqa: BLE001 - report, do not crash the lint
        return [f"ending layout: could not run the ending scripts ({exc})"]
    for where, text in samples:
        for lineno, why in layout_hits(text):
            out.append(f"{where}: line {lineno} is {why}; put the label above the command (1.176.0)")
    return out


# Card wording (1.164.0). A card in a skill file is written as a block:
#   Card: <short plain question>
#   - **<label> (Recommended)** (`word`): <what happens>. Why: <reason>
#   - **<label>** (`word`): <what happens>
# Only `Card:` lines and the option lines right under them are read, so prose
# is never checked. Since 1.200.0 the check runs on every skill. The rule is
# docs/reference/question-cards.md.
def is_v1_skill_name(name):
    """1.x skill folders. crav1-2- is kit 2.0 and is not linted here (1.205.0)."""
    return bool(re.match(r"crav1-[a-z]", name)) and name != "crav1-docs"


def skill_names(root):
    if not os.path.isdir(root):
        return ()
    return tuple(sorted(
        name for name in os.listdir(root)
        if is_v1_skill_name(name) and os.path.isdir(os.path.join(root, name))
    ))


def _card_lint_skills():
    root = os.path.join(os.path.dirname(__file__), "..", ".cursor", "skills", "crav1")
    return skill_names(root)


CARD_LINT_SKILLS = _card_lint_skills()
# Kit terms that never belong in a card's question or options.
CARD_JARGON = (
    "needs_yes",
    "needs-yes",
    "other-owner mode",
    "step name",
    "map mark",
    "progress file",
    "Owner: other",
    "Owner: self",
    "headless",
)
CARD_LINE = re.compile(r"^\s*(?:[-*]\s+)?Card:\s*(.*)$")
CARD_OPTION = re.compile(r"^\s*(?:\d+\.|[-*])\s+(.*)$")
CARD_BRACKETS = re.compile(r"[()\[\]{}<>]")
CARD_WORD = re.compile(r"^\s*\(`[^`\n]+`\)")
# An option list written inline in prose instead of a Card block.
# An option that corrects itself mid-sentence (1.190.0): "... no: on ...", "... I mean ...".
SELF_CORRECTION = re.compile(r"(?i)(?:\bno:\s|\bI mean\b|\bactually\b|\bor rather\b|\bwait,)")
INLINE_CARD = re.compile(
    r"(?i)(?:\bcard is|\boptions?:?|\boffer)\s+`[^`\n]+`\s*\(Recommended\)\s*(?:,|\bor\b|/)"
    r"|\*\*[^*\n]+\(Recommended\)\*\*\s*/\s*\*\*"
)


def _jargon(text):
    low = text.lower()
    return [word for word in CARD_JARGON if word.lower() in low]


def card_option_parts(line):
    """(label, description) of one option line, or None when it is not one."""
    match = CARD_OPTION.match(line)
    if not match:
        return None
    rest = match.group(1).strip()
    bold = re.match(r"^\*\*(.+?)\*\*(.*)$", rest)
    if bold:
        label, tail = bold.group(1), bold.group(2)
        tail = CARD_WORD.sub("", tail)
        return label.strip().rstrip(".:"), tail.strip().lstrip(":.—-").strip()
    plain = re.sub(r"`[^`\n]*`", lambda m: "x" * len(m.group(0)), rest)
    cut = plain.find(": ")
    if cut < 0:
        return rest, ""
    return rest[:cut].strip(), rest[cut + 2:].strip()


_BARE_CODE = re.compile(r"^[TCPQSI]\d+$", re.I)


def bare_code(text) -> bool:
    """True when a card header or question is only a code such as P9 (1.207.0)."""
    head = str(text or "").strip().strip("`").rstrip("?.")
    return bool(_BARE_CODE.fullmatch(head))


# A card that writes or posts names where it lands (1.220.0, docs/reference/write-destinations.md).
WRITE_VERB = re.compile(
    r"(?i)\b(?:write|writes|written|post|posts|posted|comment on|commit|commits|push|pushes|publish|"
    r"send|sends|save|saves|update the description|record|records)\b"
)
DESTINATION = re.compile(
    r"(?i)\.(?:md|ya?ml|json|txt|ps1|sh|py)\b|\bpull request\b|\bPR \d|\bwork items?\b|\bAzure Boards\b|"
    r"\borigin\b|\bspecs repo\b|\bcode repo\b|\bthe team\b|\bonly you\b|\blocally\b|\bhere only\b|"
    r"\bnothing is written\b|\bwrites nothing\b|\bchange nothing\b|\bin the spec\b|\bthe plan\b|\bthe spec\b|"
    r"\bon the branch\b|\bto the branch\b|\bfile\b|\bfolder\b|`[^`\n]*/[^`\n]*`|\bclaims\b|\bbuild map\b"
)


def destination_hits(question, options):
    """A write or post card names the destination on its first option (1.220.0)."""
    if not options:
        return []
    label, text = options[0]
    first = f"{label} {text}"
    # The card is a write or post card when its question or its first label says so.
    if not WRITE_VERB.search(f"{question} {label}"):
        return []
    if DESTINATION.search(first) or DESTINATION.search(question):
        return []
    return [f"option `{label}` writes or posts but does not say where it lands and who sees it (1.220.0)"]


# A card that asks what the user saw (1.222.0): only the user knows the answer,
# so no option is Recommended.
OBSERVATION_QUESTION = re.compile(r"(?i)^\s*(?:what did\b|what does .* show\b|what do you see\b)")


def observation_hits(question, options):
    """1.222.0: an observation card (What did ... show?) has no Recommended option."""
    if not OBSERVATION_QUESTION.match(str(question or "")):
        return []
    return [f"option `{label}` is Recommended on a question about what the user saw; "
            "only the user knows the answer, so no option is Recommended (1.222.0)"
            for label, _text in options if "(Recommended)" in str(label)]


def card_hits(question, options):
    """Problems with one card: its question and its (label, description) options."""
    hits = []
    hits.extend(observation_hits(question, options))
    if bare_code(question):
        hits.append("the question is only a code; name the item and keep the code in parentheses")
    shown = re.sub(r"\s*\([TCPQSI]\d+\)", "", question, flags=re.I)
    if CARD_BRACKETS.search(shown):
        hits.append("the question has brackets")
    for word in _jargon(question):
        hits.append(f"the question uses the kit term `{word}`")
    if question.count("?") > 1:
        hits.append("two questions on one card; ask one question per card (1.190.0)")
    if not options:
        hits.append("the card has no options")
    elif len(options) == 1:
        # 1.220.0: a confirm card always has a second way out, such as
        # `Change something` or `Not now`; one option is never a reason to go ahead.
        hits.append("the card has one option; every confirm card has at least two, e.g. `Not now` (1.220.0)")
    hits.extend(destination_hits(question, options))
    for index, (label, text) in enumerate(options):
        if bare_code(label):
            hits.append(f"option `{label}` is only a code; name the item and keep the code in parentheses")
        if len(re.findall(r"[A-Za-z0-9]+", text)) < 3:
            hits.append(f"option `{label}` does not say what happens")
        for word in _jargon(label + " " + text):
            hits.append(f"option `{label}` uses the kit term `{word}`")
        if SELF_CORRECTION.search(label + " " + text):
            hits.append(f"option `{label}` corrects itself mid-sentence; write the option once, as meant (1.190.0)")
        if index and "(Recommended)" in label:
            hits.append(f"option `{label}` is Recommended but not first")
    return hits


def card_blocks(text):
    """(line number, question, options) for each Card block outside code fences."""
    blocks, fence, lines = [], False, text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith("```"):
            fence = not fence
        match = None if fence else CARD_LINE.match(line)
        if match:
            options, j = [], i + 1
            indent = _indent(lines[j]) if j < len(lines) else 0
            while j < len(lines) and card_option_parts(lines[j]) is not None and _indent(lines[j]) == indent:
                options.append(card_option_parts(lines[j]))
                j += 1
            blocks.append((i + 1, match.group(1).strip(), options))
            i = j
            continue
        i += 1
    return blocks


def card_text_hits(text):
    """Card problems in one skill file: every Card block, plus inline option lists."""
    hits = []
    for lineno, question, options in card_blocks(text):
        hits.extend((lineno, why) for why in card_hits(question, options))
    for i, line in enumerate(text.splitlines(), 1):
        if INLINE_CARD.search(line):
            hits.append((i, "options listed inline; write a Card block"))
    return hits


def card_wording_problems(kit, skills=CARD_LINT_SKILLS):
    root = os.path.join(kit, ".cursor", "skills", "crav1")
    out = []
    for name in skills:
        skill = os.path.join(root, name)
        paths = [os.path.join(skill, "SKILL.md")]
        paths += glob.glob(os.path.join(skill, "references", "**", "*.md"), recursive=True)
        paths += glob.glob(os.path.join(skill, "branches", "**", "*.md"), recursive=True)
        for path in sorted(paths):
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            for lineno, why in card_text_hits(text):
                out.append(f"{os.path.relpath(path, kit)}:{lineno}: card wording: {why} (docs/reference/question-cards.md)")
    return out


DESIGN_CARD_SKILL = "crav1-design-architecture"
TYPE_ONLY = re.compile(r"(?i)^(keep talking|add my idea|change it|type\b.*|other\b.*|something else)$")


def design_card_hits(text):
    """1.189.0: a design card has at most 4 options, one question, and no option that only says to type."""
    hits = []
    for lineno, question, options in card_blocks(text):
        if len(options) > 4:
            hits.append((lineno, f"{len(options)} options; a card holds at most 4, typed input goes through Other"))
        if question.count("?") > 1:
            hits.append((lineno, "more than one question on one card"))
        for label, desc in options:
            if TYPE_ONLY.match(label.replace(" (Recommended)", "").strip()) or re.match(r"(?i)^type\b", desc):
                hits.append((lineno, f"option `{label}` only says to type; typed input goes through the Other field"))
    return hits


def explain_tech_problems(kit):
    """1.192.0: the /crav1-explain-tech sample answers keep the fixed shape and word counts."""
    skill = os.path.join(kit, ".cursor", "skills", "crav1", "crav1-explain-tech")
    et = _load_script(os.path.join(skill, "scripts", "explain_tech.py"), "kit_lint_explain_tech_check")
    out = []
    for name, deeper in (("sample-short.md", False), ("sample-not-in-spec.md", False), ("sample-deeper.md", True)):
        path = os.path.join(skill, "assets", name)
        if not os.path.isfile(path):
            out.append(f"{os.path.relpath(path, kit)}: missing sample answer")
            continue
        with open(path, encoding="utf-8") as fh:
            res = et.check(fh.read(), deeper)
        out += [f"{os.path.relpath(path, kit)}: explain-tech answer: {p}" for p in res["problems"]]
    return out


def design_card_problems(kit):
    skill = os.path.join(kit, ".cursor", "skills", "crav1", DESIGN_CARD_SKILL)
    paths = [os.path.join(skill, "SKILL.md")]
    for sub in ("references", "assets"):
        paths += glob.glob(os.path.join(skill, sub, "**", "*.md"), recursive=True)
    out = []
    for path in sorted(paths):
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        for lineno, why in design_card_hits(text):
            out.append(f"{os.path.relpath(path, kit)}:{lineno}: design card: {why} (docs/reference/question-cards.md)")
    return out


def bytecode_problems(kit):
    out = []
    for path in sorted(py_entry_points(kit)):
        problem = bytecode_problem(path)
        if problem:
            out.append(f"{os.path.relpath(path, kit)}: {problem}")
    return out


def invocation_problems(kit):
    """Documented script commands (1.144.0). See scripts/check-script-invocations.py."""
    path = os.path.join(kit, "scripts", "check-script-invocations.py")
    proc = subprocess.run([sys.executable, path, kit], capture_output=True, text=True)
    lines = [line[6:] for line in (proc.stdout or "").splitlines() if line.startswith("FAIL  ")]
    if proc.returncode and not lines:
        detail = (proc.stderr or proc.stdout or "script invocation check failed").strip()
        lines.append(detail)
    return lines


def vendor_problems(kit):
    """1.202.0: Codex and Copilot trees match the per-vendor rules."""
    path = os.path.join(kit, "scripts", "sync-crav1-vendors.py")
    if not os.path.isfile(path):
        return ["scripts/sync-crav1-vendors.py is missing"]
    proc = subprocess.run([sys.executable, path, "--lint", "--root", kit], capture_output=True, text=True)
    lines = [line[6:] for line in (proc.stdout or "").splitlines() if line.startswith("FAIL  ")]
    if proc.returncode and not lines:
        detail = (proc.stderr or proc.stdout or "vendor lint failed").strip()
        lines.append(detail)
    return lines


def maintainer_tool_problems(kit):
    """1.199.0: the maintainer-only kit_dry_run tester is never named where users or skills read it.

    Skills, their copies, plugin files, docs/ (skills.yaml included) and the
    README stay silent about it; CONTRIBUTING.md and the repo's top-level
    scripts/ are the only places it lives. The CHANGELOG is bundled into
    crav1-docs, so it describes the tester without its file name.
    """
    out = []
    word = "kit_dry_run"
    roots = [os.path.join(kit, part) for part in (".cursor", ".claude", "plugins", "docs")]
    singles = [os.path.join(kit, name) for name in ("README.md", "CHANGELOG.md", "SUPPORT.md")]
    paths = list(singles)
    for root in roots:
        for folder, _dirs, names in os.walk(root):
            if "__pycache__" in folder:
                continue
            paths += [os.path.join(folder, name) for name in names]
    for path in paths:
        if not os.path.isfile(path) or path.endswith((".pyc", ".png", ".jpg", ".gif", ".pptx")):
            continue
        try:
            text = open(path, encoding="utf-8").read()
        except (OSError, UnicodeDecodeError):
            continue
        if word in text:
            out.append(f"{os.path.relpath(path, kit)}: names the maintainer-only kit_dry_run tester; keep it to CONTRIBUTING.md and scripts/")
    return out


# 1.222.0: a walk record's pull request is read only by task_state.pr_of. A
# whole-text `PR <n>` regex copied into another script read task titles as
# the record's pull request.
PR_HELPER = os.path.join("crav1-tasks-ready-to-build", "scripts", "task_state.py")
WHOLE_TEXT_PR = re.compile(r"\(\?:PR\|pull request\)")


def whole_text_pr_hits(text):
    """Lines of a script that copy the whole-text PR regex."""
    return [number for number, line in enumerate((text or "").splitlines(), 1) if WHOLE_TEXT_PR.search(line)]


def pr_regex_problems(kit):
    out = []
    root = os.path.join(kit, ".cursor", "skills", "crav1")
    for path in sorted(glob.glob(os.path.join(root, "crav1-*", "scripts", "*.py"))):
        rel = os.path.relpath(path, root)
        if rel == PR_HELPER or not is_v1_skill_name(rel.split(os.sep)[0]):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError):
            continue
        for number in whole_text_pr_hits(text):
            out.append(f"{os.path.relpath(path, kit)}:{number}: a whole-text PR regex; read a walk record's pull "
                       "request with task_state.pr_of, a single line with task_state.named_prs")
    return out


# 1.222.0: an ending gives one ordered Run next and one recommended step. The
# merge steps (merge-pr, open-pr's Match line) may write a pull request as
# merged; nothing else offers it, and no ending offers ways around a hold.
MERGE_STEP_SKILLS = ("crav1-merge-pr", "crav1-open-pr")
_NEGATED = re.compile(r"(?i)\b(never|not|no)\b")
_FENCE = re.compile(r"^```[^\n]*\n(.*?)^```", re.M | re.S)


def ending_workaround_hits(text, kit=None):
    """Problems in one ending: ways around a hold, or a pull request written as merged (1.222.0)."""
    mod = _kit_module(kit or os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "crav1-tasks-ready-to-build", "run_ending.py")
    if mod is None:
        return []
    return mod.workaround_hits(text)


def two_run_next_blocks(text):
    """Fenced examples that hold more than one `Run next:` line (1.222.0)."""
    out = []
    for match in _FENCE.finditer(text or ""):
        body = match.group(1)
        if sum(1 for line in body.splitlines() if line.strip().startswith("Run next:")) > 1:
            out.append(text[: match.start()].count("\n") + 1)
    return out


def ending_rule_problems(kit):
    out = []
    root = os.path.join(kit, ".cursor", "skills", "crav1")
    mod = _kit_module(kit, "crav1-tasks-ready-to-build", "run_ending.py")
    if mod is None:
        return out
    paths = sorted(glob.glob(os.path.join(root, "crav1-*", "**", "*.md"), recursive=True))
    for path in paths:
        rel = os.path.relpath(path, root)
        skill = rel.split(os.sep)[0]
        if not is_v1_skill_name(skill):
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
        except (OSError, UnicodeDecodeError):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if mod.WAYS_AROUND.search(line) and not _NEGATED.search(line):
                out.append(f"{os.path.relpath(path, kit)}:{number}: offers ways around; the kit decides and gives one command")
            if skill not in MERGE_STEP_SKILLS and mod.MERGED_WRITE.search(line) and not _NEGATED.search(line):
                out.append(f"{os.path.relpath(path, kit)}:{number}: writes a pull request as merged outside the merge steps")
        for number in two_run_next_blocks(text):
            out.append(f"{os.path.relpath(path, kit)}:{number}: an example ending with more than one Run next block")
    return out


def _kit_module(kit, skill, name):
    import importlib.util
    path = os.path.join(kit, ".cursor", "skills", "crav1", skill, "scripts", name)
    if not os.path.isfile(path):
        return None
    spec = importlib.util.spec_from_file_location(f"lint_{name[:-3]}", path)
    mod = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(mod)
    return mod


DRAFT_LEAD = re.compile(r"^(?:Reply|Comment|Message) draft:\s*$")


def reply_draft_problems(kit):
    """1.221.0: drafts for a pull request thread or other people have no kit-only words.

    Checks every fenced block a skill file leads with `Reply draft:`,
    `Comment draft:` or `Message draft:`, and the replies the kit's scripts
    draft (review-pr fix replies, the build walk's push comment), with skill
    crav1-pr-status scripts/plain_reply.py.
    """
    plain = _kit_module(kit, "crav1-pr-status", "plain_reply.py")
    if plain is None:
        return ["crav1-pr-status/scripts/plain_reply.py is missing (1.221.0)"]
    out = []
    root = os.path.join(kit, ".cursor", "skills", "crav1")
    for path in sorted(glob.glob(os.path.join(root, "*", "**", "*.md"), recursive=True)):
        if os.sep + "crav1-docs" + os.sep in path:
            continue
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        for i, line in enumerate(lines):
            if not DRAFT_LEAD.match(line.strip()):
                continue
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j >= len(lines) or not lines[j].lstrip().startswith("```"):
                continue
            k = j + 1
            body = []
            while k < len(lines) and not lines[k].lstrip().startswith("```"):
                body.append(lines[k])
                k += 1
            for hit in plain.hits("\n".join(body)):
                out.append(f"{os.path.relpath(path, kit)}:{j + 1 + hit['line']}: reply draft has kit-only words "
                           f"(`{hit['word']}`, {hit['what']}); write it in plain words (1.221.0)")
    fix = _kit_module(kit, "crav1-review-pr", "fix_review.py")
    if fix is not None:
        samples = [({"action": "fix", "needs_test": True}, "a1b2c3d", "T12 ticked; verify row updated in the specs repo")]
        samples += [({"action": "pushback", "pushback_kind": kind}, None, None)
                    for kind in ("history", "outside", "mismatch", "scope")]
        for row, sha, summary in samples:
            text = fix.reply_body(row, sha, summary) or ""
            for hit in plain.hits(text):
                out.append(f"crav1-review-pr/scripts/fix_review.py: {row['action']} reply has kit-only words (`{hit['word']}`) (1.221.0)")
    walk = _kit_module(kit, "crav1-build-walk", "build_walk.py")
    if walk is not None:
        body = walk.push_comment("feature/some-feature", 71, "T12 built and ticked, verify row added. Tests pass.")["body"]
        for hit in plain.hits(body):
            out.append(f"crav1-build-walk/scripts/build_walk.py: push comment has kit-only words (`{hit['word']}`) (1.221.0)")
    return out


SCRIPT_WORDS = re.compile(r"(?i)\b(?:plan|as read|script|follow the)\b")
OUTCOME_SKILLS = ("crav1-fix-bug", "crav1-review-pr", "crav1-update-kit")


def _label_hits(where, question, labels):
    out = []
    if len(labels) < 2:
        out.append(f"{where}: card `{question}` has fewer than two options (1.220.0)")
    elif not str(labels[0]).endswith("(Recommended)"):
        out.append(f"{where}: card `{question}` does not lead with its recommended option")
    for label in labels:
        word = SCRIPT_WORDS.search(str(label))
        if word:
            out.append(f"{where}: option `{label}` uses the script word `{word.group(0)}`; say the outcome (1.221.0)")
    return out


def outcome_card_problems(kit):
    """1.221.0: fix-bug, pr-review and update-kit cards are worded by outcome.

    No script word (plan, as read, script) in an option label, in the skill
    files' Card blocks or in the cards their scripts build; a card that a
    posted promise contradicts leads with the fix and has no skip option.
    """
    out = []
    root = os.path.join(kit, ".cursor", "skills", "crav1")
    for skill in OUTCOME_SKILLS:
        folder = os.path.join(root, skill)
        paths = [os.path.join(folder, "SKILL.md")]
        paths += glob.glob(os.path.join(folder, "references", "**", "*.md"), recursive=True)
        paths += glob.glob(os.path.join(folder, "branches", "**", "*.md"), recursive=True)
        for path in sorted(p for p in paths if os.path.isfile(p)):
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            for lineno, question, options in card_blocks(text):
                for label, _desc in options:
                    word = SCRIPT_WORDS.search(label)
                    if word:
                        out.append(f"{os.path.relpath(path, kit)}:{lineno}: option `{label}` uses the script word "
                                   f"`{word.group(0)}`; say the outcome (1.221.0)")
    fix = _kit_module(kit, "crav1-review-pr", "fix_review.py")
    if fix is not None and hasattr(fix, "plan_card"):
        normal = [{"thread": "104", "action": "fix"}, {"thread": "105", "action": "skip"}]
        promised = [{"thread": "104", "action": "fix", "contradiction": True}]
        for rows in (normal, promised):
            card = fix.plan_card(rows, "71")
            labels = [o["label"] for o in card["options"]]
            out += _label_hits("crav1-review-pr/scripts/fix_review.py plan card", card["question"], labels)
            if rows is promised and any(re.search(r"(?i)\bskip\b|\bfollow\b", label) for label in labels):
                out.append("crav1-review-pr/scripts/fix_review.py: a promise card offers to follow the skip (1.221.0)")
        reply = fix.card_for("104", "71")
        out += _label_hits("crav1-review-pr/scripts/fix_review.py reply card", reply["question"],
                           [o["label"] for o in reply["options"]])
    gap = _kit_module(kit, "crav1-fix-bug", "gap_path.py")
    if gap is not None:
        with open(os.path.join(root, "crav1-fix-bug", "scripts", "gap_path.py"), encoding="utf-8") as handle:
            source = handle.read()
        for line in source.splitlines():
            if re.match(r'\s*(?:small|spec) = .*"', line) or line.strip().startswith('else "'):
                for literal in re.findall(r'"([^"]+)"', line):
                    word = SCRIPT_WORDS.search(literal)
                    if word and "/crav1-" not in literal:
                        out.append(f"crav1-fix-bug/scripts/gap_path.py: option `{literal}` uses the script word "
                                   f"`{word.group(0)}` (1.221.0)")
    update = _kit_module(kit, "crav1-update-kit", "update_kit.py")
    if update is not None:
        for args in ((3, False, "develop"), (0, True, None)):
            card = update.update_card(*args) or {}
            labels = [o.get("label", "") for o in card.get("options") or []]
            if not labels:
                out.append("crav1-update-kit/scripts/update_kit.py: the update card has no outcome labels (1.221.0)")
                continue
            out += _label_hits("crav1-update-kit/scripts/update_kit.py update card", card.get("question"), labels)
    return out


GUIDED_STEP = re.compile(r"^(\s*)- Step (gate|setup|pre-check|action|wait|verify|resume):\s*\S")
GUIDED_EXPECTED = re.compile(r"^\s+- (?:Expected|Expect):\s*\S", re.I)
GUIDED_COMMAND = re.compile(r"^\s+- (Run|Check):\s*\S")
GUIDED_OWNER = re.compile(r"\(by (?:you|the kit|the host tool)\)\s*$", re.I)


def guided_rule_hits(text):
    """1.226.0: (line, problem) for a gate step after a setup or action in one block,
    and a Run: or Check: line in a step block that does not name its owner."""
    lines = text.splitlines()
    out = []
    work_at = None
    block_indent = None
    for i, line in enumerate(lines):
        match = GUIDED_STEP.match(line)
        if match:
            indent = len(match.group(1))
            if block_indent is None or indent != block_indent:
                work_at, block_indent = None, indent
            kind = match.group(2)
            if kind == "gate" and work_at:
                out.append((i + 1, f"gate step after the {work_at} step; a gate check comes first"))
            elif kind in ("setup", "pre-check", "action", "wait") and not work_at:
                work_at = kind
            continue
        if block_indent is not None and line.strip() and len(line) - len(line.lstrip()) <= block_indent \
                and not GUIDED_STEP.match(line):
            work_at, block_indent = None, None
            continue
        if block_indent is not None and GUIDED_COMMAND.match(line) and not GUIDED_OWNER.search(line):
            out.append((i + 1, f"{GUIDED_COMMAND.match(line).group(1)}: line names no owner "
                               "(by you, by the kit or by the host tool)"))
    return out


def guided_step_hits(text):
    """1.222.0: (line, kind) of each guided step, other than resume, with no Expected: line."""
    lines = text.splitlines()
    out = []
    for i, line in enumerate(lines):
        match = GUIDED_STEP.match(line)
        if not match or match.group(2) == "resume":
            continue
        indent = len(match.group(1))
        has = False
        for nxt in lines[i + 1:]:
            if not nxt.strip() or len(nxt) - len(nxt.lstrip()) <= indent:
                break
            has = has or bool(GUIDED_EXPECTED.match(nxt))
        if not has:
            out.append((i + 1, match.group(2)))
    return out


def guided_step_problems(kit):
    """1.222.0: every guided manual step states its exact expected result.

    A step block in a skill file or a doc page needs an Expected: line on every
    step but resume, and manual_step.py must refuse a step without one.
    """
    out = []
    paths = glob.glob(os.path.join(kit, ".cursor", "skills", "crav1", "*", "**", "*.md"), recursive=True)
    paths += glob.glob(os.path.join(kit, "docs", "**", "*.md"), recursive=True)
    for path in sorted(paths):
        if os.sep + "crav1-docs" + os.sep in path:
            continue
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        for lineno, kind in guided_step_hits(text):
            out.append(f"{os.path.relpath(path, kit)}:{lineno}: guided step `{kind}` has no Expected: result; "
                       "say exactly what passes (1.222.0)")
        for lineno, problem in guided_rule_hits(text):
            out.append(f"{os.path.relpath(path, kit)}:{lineno}: {problem} (1.226.0)")
    manual = _kit_module(kit, "crav1-build-walk", "manual_step.py")
    if manual is not None and hasattr(manual, "missing_fields"):
        step = {"kind": "verify", "what": "Check it is there.", "why": "it proves the step", "run": [],
                "check": "az group show -n rg-sample-org", "otherwise": "missing: run the action again"}
        if not any(m.startswith("verify: expected") for m in manual.missing_fields([step])):
            out.append("crav1-build-walk/scripts/manual_step.py: a step whose check has no Expected: line "
                       "is not refused (1.222.0)")
        if hasattr(manual, "order_problems") and hasattr(manual, "owner_problems"):
            gate_late = [{"kind": "action", "what": "x"}, {"kind": "gate", "what": "y"}]
            if not manual.order_problems(gate_late):
                out.append("crav1-build-walk/scripts/manual_step.py: a gate after an action is not refused (1.226.0)")
            if not manual.owner_problems([dict(step, check_owner="")]):
                out.append("crav1-build-walk/scripts/manual_step.py: a command with no owner is not refused (1.226.0)")
        else:
            out.append("crav1-build-walk/scripts/manual_step.py: no gate-order or owner check (1.226.0)")
    return out


CHAT_HTML = re.compile(r"(?i)<br\s*/?>")


def chat_html_hits(text):
    """1.222.0: (line, tag) for each `<br>` outside a code span; chat tables are plain Markdown."""
    out = []
    for i, line in enumerate(str(text or "").splitlines(), 1):
        bare = re.sub(r"`[^`\n]*`", "", line)
        for match in CHAT_HTML.finditer(bare):
            out.append((i, match.group(0)))
    return out


def chat_html_problems(kit):
    """1.222.0: no `<br>` in a skill file, a doc, a skill script, or a printed ending or card.

    The rule is docs/reference/run-ending.md, Tables in chat.
    """
    out = []
    root = os.path.join(kit, ".cursor", "skills", "crav1")
    paths = glob.glob(os.path.join(root, "*", "**", "*.md"), recursive=True)
    paths += glob.glob(os.path.join(root, "*", "**", "*.py"), recursive=True)
    paths += glob.glob(os.path.join(kit, "docs", "**", "*.md"), recursive=True)
    for path in sorted(paths):
        if os.sep + "crav1-docs" + os.sep in path or "__pycache__" in path:
            continue
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        for lineno, tag in chat_html_hits(text):
            out.append(f"{os.path.relpath(path, kit)}:{lineno}: `{tag}` in chat text; a table cell joins its parts "
                       "with `; ` or moves them to a list under the table (1.222.0, docs/reference/run-ending.md)")
    try:
        samples = ending_samples(kit)
    except Exception:  # noqa: BLE001 - the ending lint reports a broken sample
        samples = []
    for where, text in samples:
        for lineno, tag in chat_html_hits(text):
            out.append(f"{where}: line {lineno} has `{tag}`; chat tables are plain Markdown (1.222.0)")
    return out


REF_MAX = 6 * 1024
READ_FIRST_MAX = 15 * 1024
LOAD_BASELINE = os.path.join("scripts", "load-size-baseline.tsv")
_READ_FIRST = re.compile(r"(?i)\bread\b.*?(?:\bfirst\b|\bevery run\b|\bup front\b|\bat the start\b|\bbefore anything\b"
                         r"|\bonce\b\s*(?:[.,;:)]|$|\bfrom\b|\bbefore\b|\bat\b))")
_READ_COND = re.compile(r"(?i)\bonly\b|\bwhen\b|\bif\b|\bunless\b|\bwhere\b|\bon `|\bnever\b|\bdo not\b")
_REF_PATH = re.compile(r"((?:references|branches)/[\w./-]+\.md)")


def read_first_files(skill_dir):
    """1.222.0: the files a SKILL.md says to read at every start (no condition), SKILL.md first."""
    path = os.path.join(skill_dir, "SKILL.md")
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    files = ["SKILL.md"]
    for para in text.split("\n"):
        for sentence in re.split(r"(?<=[.!?])\s+", para):
            if _READ_FIRST.search(sentence) and not _READ_COND.search(sentence):
                for rel in _REF_PATH.findall(sentence):
                    if os.path.isfile(os.path.join(skill_dir, rel)) and rel not in files:
                        files.append(rel)
    return files


def load_baseline(kit):
    """path -> bytes allowed, for files that were already over a limit when 1.222.0 added it."""
    out = {}
    path = os.path.join(kit, LOAD_BASELINE)
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                parts = line.rstrip("\n").split("\t")
                if len(parts) == 2 and parts[1].isdigit() and not line.startswith("#"):
                    out[parts[0]] = int(parts[1])
    return out


def load_size_problems(kit, baseline=None):
    """1.222.0: a reference file over 6 KB, or a skill whose read-first list is over 15 KB.

    A file already over the limit in 1.222.0 is in scripts/load-size-baseline.tsv
    and is flagged only when it grows; split it by step to take it off the list.
    """
    baseline = load_baseline(kit) if baseline is None else baseline
    out = []
    root = os.path.join(kit, ".cursor", "skills", "crav1")
    for skill in sorted(os.listdir(root)):
        folder = os.path.join(root, skill)
        if skill == "crav1-docs" or not os.path.isfile(os.path.join(folder, "SKILL.md")):
            continue
        refs = glob.glob(os.path.join(folder, "references", "**", "*.md"), recursive=True)
        refs += glob.glob(os.path.join(folder, "branches", "**", "*.md"), recursive=True)
        for path in sorted(refs):
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            size = os.path.getsize(path)
            if size <= REF_MAX:
                continue
            allowed = baseline.get(rel)
            if allowed is None:
                out.append(f"{rel}: {size} bytes, over the 6 KB reference limit; move the rest into the step "
                           "file that uses it (1.222.0)")
            elif size > allowed:
                out.append(f"{rel}: {size} bytes, grew past its baseline of {allowed}; split it by step (1.222.0)")
        files = read_first_files(folder)
        total = sum(os.path.getsize(os.path.join(folder, f)) for f in files)
        key = f"{skill}/read-first"
        if total > READ_FIRST_MAX and total > baseline.get(key, 0):
            out.append(f"{skill}: the read-first list ({', '.join(files)}) is {total} bytes, over 15 KB; "
                       "load the rest only on the branch that needs it (1.222.0)")
    return out


# 2.0.0-alpha.48 (1.2): the 2.0 checks resolve their paths from the kit root. A kit tree keeps its engine at the
# root from 2.0.0 and in v2/ before it (crav1_2/names.py, KIT_ENGINE_DIRS); the first that holds the engine wins.
KIT_ENGINE_DIRS = ("", "v2")


def engine_dir(kit):
    """The 2.0 engine folder of a kit tree, relative to the kit root ("" at the root, "v2" before 2.0.0)."""
    for folder in KIT_ENGINE_DIRS:
        if os.path.isfile(os.path.join(kit, folder, "crav1_2", "names.py")):
            return folder
    return KIT_ENGINE_DIRS[-1]


def _engine_rel(kit, *parts):
    folder = engine_dir(kit)
    return "/".join(part for part in (folder, *parts) if part)


LEDGER = os.path.join("v2", "docs", "parity-ledger.md")  # the place before 2.0.0; ledger_path(kit) resolves it
# 2.0.0-alpha.46: through alpha.46, so a row deferred to a later alpha can name its Part.
# 2.0.0-alpha.49 (1.1): the reconciled plan's owner Parts `later`, `kit tooling` and `dropped`, and alpha.20 to alpha.49.
# `carried` was retired on 2026-12-20 (Area 11 D12): it is no Part and no status any more.
LEDGER_PARTS = {"Part 0", "later", "kit tooling", "dropped"} | {f"alpha.{n}" for n in range(20, 50)}
RETIRED_STATUS = "carried"
_PORTED = re.compile(r"\|\s*ported \(([^)]*)\)\s*\|")
_TEST_REF = re.compile(r"([\w.-]+\.py)::(\w+)::(\w+)")


def ledger_rel(kit):
    return _engine_rel(kit, "docs", "parity-ledger.md")


def ledger_problems(kit):
    """Kit 2.0 parity ledger: one Part per capability, and every `ported` row names a real test.

    The Part ids are the reconciled full-path plan's (Part 0, alpha.20 to alpha.49, and the owner Parts `later`,
    `kit tooling` and `dropped`, 2.0.0-alpha.49), so a deferred capability can name the alpha it moved to.
    A ported row names `file::Class::test` under v2/tests/ (the ledger's rule "ported needs proof").
    """
    LEDGER = ledger_rel(kit)  # noqa: N806  the report names the ledger where it is
    path = os.path.join(kit, LEDGER)
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as handle:
        lines = handle.read().split("\n")
    out, header, tests, status = [], None, {}, None
    for lineno, line in enumerate(lines, 1):
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        if cells[:1] == ["Function"] and "Status" in cells:
            status = cells.index("Status")
        elif status is not None and not cells:
            status = None
        elif status is not None and len(cells) > status and cells[status].startswith(RETIRED_STATUS):
            out.append(f"{LEDGER}:{lineno}: the status `{RETIRED_STATUS}` was retired on 2026-12-20; the row is "
                       "`not yet`, `later` or another status of the reconciled ledger")
        if cells[:2] == ["ID", "Area"]:
            header = cells
        elif header and cells and re.fullmatch(r"C\d{3}", cells[0]):
            if "Status" in header and len(cells) == len(header) and \
                    cells[header.index("Status")].strip("`").startswith(RETIRED_STATUS):
                out.append(f"{LEDGER}:{lineno}: {cells[0]} has the retired status `{RETIRED_STATUS}`")
            if "Part" not in header or len(cells) != len(header):
                out.append(f"{LEDGER}:{lineno}: {cells[0]} has no Part column value")
            elif cells[header.index("Part")].strip("`") not in LEDGER_PARTS:
                out.append(f"{LEDGER}:{lineno}: {cells[0]} Part is {cells[header.index('Part')] or 'empty'}, "
                           "not one Part id of the 2.0 plan")
        elif header and not cells:
            header = None
        for ref in _PORTED.findall(line):
            match = _TEST_REF.fullmatch(ref.strip())
            if not match:
                out.append(f"{LEDGER}:{lineno}: ported ({ref}) does not name file::Class::test")
                continue
            name, cls, test = match.groups()
            if name not in tests:
                test_path = os.path.join(kit, _engine_rel(kit, "tests", name))
                tests[name] = None
                if os.path.isfile(test_path):
                    with open(test_path, encoding="utf-8") as handle:
                        tests[name] = handle.read()
            source = tests[name]
            block = source and re.search(rf"^class {cls}\b.*?(?=^class |\Z)", source, re.M | re.S)
            if not block or not re.search(rf"^    def {test}\(", block.group(0), re.M):
                out.append(f"{LEDGER}:{lineno}: ported ({ref}) names no test under {_engine_rel(kit, 'tests')}/")
    return out


def ledger_gate(kit):
    """The cutover gate count (2.0.0-alpha.46): the function rows still `not yet`, by capability.

    The gate for 2.0.0 is zero such rows. In a normal lint run it is a report, not a failure: `main` prints it after
    the problems; `kit-lint.py . --gate` (2.0.0-alpha.49) fails while it is not zero. Returns
    {"rows": <count>, "capabilities": {"C001": <count>, ...}, "items": [{"capability", "title", "line", "function"}]},
    empty when there is no ledger. `line` is the row's line in the ledger, `function` its Function cell, `title` the
    capability's heading.
    """
    path = os.path.join(kit, ledger_rel(kit))
    out = {"rows": 0, "capabilities": {}, "items": []}
    if not os.path.isfile(path):
        return out
    cap, status = None, None
    with open(path, encoding="utf-8") as handle:
        for lineno, line in enumerate(handle.read().split("\n"), 1):
            heading = re.match(r"^### (C\d{3}): (.*)$", line)
            if heading:
                cap, status, title = heading.group(1), None, heading.group(2).strip()
                continue
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]]
            if cells[:1] == ["Function"] and "Status" in cells:
                status = cells.index("Status")
            elif cap and status is not None and len(cells) > status and cells[status].startswith("not yet"):
                out["rows"] += 1
                out["capabilities"][cap] = out["capabilities"].get(cap, 0) + 1
                out["items"].append({"capability": cap, "title": title, "line": lineno, "function": cells[0]})
            elif not cells:
                status = None
    return out


def ledger_gate_line(gate, enforced=False):
    """One line for the cutover gate; the capabilities with the most rows first. `enforced` is the `--gate` run."""
    if not gate["rows"]:
        return "ledger gate: 0 not yet rows; the 2.0.0 cutover gate is met"
    worst = sorted(gate["capabilities"].items(), key=lambda item: (-item[1], item[0]))
    shown = ", ".join(f"{cap} {count}" for cap, count in worst[:5])
    tail = "the gate fails until it is zero" if enforced else "a report on this branch, the 2.0.0 gate is zero"
    return (f"ledger gate: {gate['rows']} not yet row(s) in {len(gate['capabilities'])} capabilities "
            f"(most: {shown}); {tail}")


GATE_FLAG = "--gate"  # 2.0.0-alpha.49 (1.1): the enforced cutover gate


def ledger_gate_rows(gate):
    """Every `not yet` row of the gate, grouped by capability in ledger order: one heading line per capability."""
    out, cap = [], None
    for item in gate.get("items", []):
        if item["capability"] != cap:
            cap = item["capability"]
            out.append(f"{cap}: {gate['capabilities'][cap]} not yet row(s)")
        out.append(f"  line {item['line']}: {item['function']}")
    return out


# 2.0.0-alpha.49 (2.13): the full per-row gate list lives in the release checklist, between these two lines, and
# kit lint fails when it is stale. `kit-lint.py . --write-gate-block` writes it from the ledger.
GATE_BLOCK = ("<!-- ledger gate: start -->", "<!-- ledger gate: end -->")
WRITE_GATE_BLOCK_FLAG = "--write-gate-block"


def checklist_rel(kit):
    return _engine_rel(kit, "docs", "release-checklist.md")


def ledger_gate_block(gate, ledger):
    """The checklist block: the total, then every `not yet` row grouped by capability, with its ledger line."""
    if not gate["rows"]:
        body = ["The gate is met: no function row is `not yet`."]
    else:
        body = [f"{gate['rows']:,} `not yet` rows in {len(gate['capabilities'])} capabilities, in ledger order. "
                f"Each row names its line in `{os.path.basename(ledger)}`, beside this checklist. Generated by "
                f"`kit-lint.py . {WRITE_GATE_BLOCK_FLAG}`; "
                "kit lint fails when this list is stale."]
        cap = None
        for item in gate["items"]:
            if item["capability"] != cap:
                cap = item["capability"]
                count = gate["capabilities"][cap]
                body += ["", f"#### {cap}: {item['title']} ({count} row{'s' if count != 1 else ''})", ""]
            body.append(f"- line {item['line']}: {item['function']}")
    return "\n".join([GATE_BLOCK[0], "", *body, "", GATE_BLOCK[1]])


def _gate_block_span(text):
    start, end = text.find(GATE_BLOCK[0]), text.find(GATE_BLOCK[1])
    if start < 0 or end < start:
        return None
    return start, end + len(GATE_BLOCK[1])


def gate_block_problems(kit):
    """The release checklist's gate block matches the ledger (2.0.0-alpha.49). No checklist or no ledger: nothing."""
    path, ledger = os.path.join(kit, checklist_rel(kit)), ledger_rel(kit)
    if not os.path.isfile(path) or not os.path.isfile(os.path.join(kit, ledger)):
        return []
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    span = _gate_block_span(text)
    if span is None:
        return [f"{checklist_rel(kit)}: no ledger gate block ({GATE_BLOCK[0]} ... {GATE_BLOCK[1]})"]
    if text[span[0]:span[1]] != ledger_gate_block(ledger_gate(kit), ledger):
        return [f"{checklist_rel(kit)}: the ledger gate block is stale; run "
                f"`python3 scripts/kit-lint.py . {WRITE_GATE_BLOCK_FLAG}`"]
    return []


def write_gate_block(kit):
    """Write the gate block into the release checklist, between its two marker lines; nothing else changes."""
    path = os.path.join(kit, checklist_rel(kit))
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    span = _gate_block_span(text)
    if span is None:
        print(f"Refused: {checklist_rel(kit)} has no {GATE_BLOCK[0]} and {GATE_BLOCK[1]} lines.")
        return 2
    block = ledger_gate_block(ledger_gate(kit), ledger_rel(kit))
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text[:span[0]] + block + text[span[1]:])
    print(f"Wrote the ledger gate block in {checklist_rel(kit)}.")
    return 0


def main_gate(kit):
    """`kit-lint.py <kit> --gate`: the 2.0.0 cutover gate, enforced (2.0.0-alpha.49, 1.1).

    Prints every `not yet` row, grouped by capability, then the gate line. Exits 0 only when the ledger exists, has
    no ledger problem and has no `not yet` row; exits 1 otherwise. A kit tooling row is outside the gate.
    """
    rel = ledger_rel(kit)
    if not os.path.isfile(os.path.join(kit, rel)):
        print(f"ledger gate: no parity ledger at {rel}; the gate cannot be counted")
        return 1
    problems = ledger_problems(kit)
    for e in problems: print("FAIL  " + e)
    gate = ledger_gate(kit)
    for line in ledger_gate_rows(gate): print(line)
    print(ledger_gate_line(gate, enforced=True))
    return 1 if problems or gate["rows"] else 0


# Kit 2.0 names (2.0.0-alpha.21): engine code and the installer read the project folder, the skill
# prefix, and the install paths from v2/crav1_2/names.py. The scan covers only engine code and
# install.py, so CHANGELOG, the parity ledger, audits, docs, and skill folder names are outside it.
OLD_NAME_SCOPE = ("crav1_2/**/*.py", "install.py")  # under the engine folder (2.0.0-alpha.48)
OLD_NAME_ALLOWED = ("crav1_2/names.py",)  # the names themselves and the rename table
_OLD_NAME = re.compile(r"\.crav1-2(?![\w-])|crav1-2-")


def old_name_problems(kit):
    """A literal old project folder name or skill prefix in engine code or install.py outside names.py."""
    out = []
    allowed = {_engine_rel(kit, rel) for rel in OLD_NAME_ALLOWED}
    for pattern in OLD_NAME_SCOPE:
        for path in sorted(glob.glob(os.path.join(kit, _engine_rel(kit, pattern)), recursive=True)):
            rel = os.path.relpath(path, kit).replace(os.sep, "/")
            if rel in allowed or "__pycache__" in rel:
                continue
            with open(path, encoding="utf-8") as handle:
                for lineno, line in enumerate(handle, 1):
                    match = _OLD_NAME.search(line)
                    if match:
                        out.append(f"{rel}:{lineno}: spells {match.group(0)!r}; read it from crav1_2/names.py "
                                   "(2.0.0-alpha.21)")
    return out


# Kit 2.0 content root (2.0.0-alpha.25): every human-readable path the engine reads or writes sits under one
# visible folder named in v2/crav1_2/names.py. Engine code, the installer, 2.0 skills and agents, and the 2.0
# tests never spell an old content path: the 1.x docs folders the engine used before, a root sot/ folder, or
# the retired sot/originals/ home. Read-only 1.x paths are spelled once, as LEGACY_1X constants in names.py.
CONTENT_ROOT_SCOPE = ("crav1_2/**/*.py", "crav1_2/**/*.md", "install.py", "skills/**/*.md",
                      "agents/**/*.md", "tests/**/*.py")  # under the engine folder (2.0.0-alpha.48)
CONTENT_ROOT_ALLOWED = ("crav1_2/names.py",)
# A root sot/ is "sot/" with no path, word, dot or hyphen in front of it: crav1/sot/ and add-to-sot/ pass.
_OLD_CONTENT = re.compile(r"docs/specs|docs/system|docs/architecture|sot/originals|(?<![\w./-])sot/")


def content_root_problems(kit):
    """An old content path in engine code, the installer, 2.0 skills and agents, or 2.0 tests outside names.py."""
    out = []
    allowed = {_engine_rel(kit, rel) for rel in CONTENT_ROOT_ALLOWED}
    for pattern in CONTENT_ROOT_SCOPE:
        for path in sorted(glob.glob(os.path.join(kit, _engine_rel(kit, pattern)), recursive=True)):
            rel = os.path.relpath(path, kit).replace(os.sep, "/")
            if rel in allowed or "__pycache__" in rel:
                continue
            with open(path, encoding="utf-8") as handle:
                for lineno, line in enumerate(handle, 1):
                    match = _OLD_CONTENT.search(line)
                    if match:
                        out.append(f"{rel}:{lineno}: spells {match.group(0)!r}; name content paths through "
                                   "crav1_2/names.py or crav1_2/paths.py (2.0.0-alpha.25)")
    return out


# 2.0 test names (2.0.0-alpha.48, 1.2): a 2.0 test reads the project folder, the skill prefix, the plugin id and the
# kit layout from crav1_2/names.py (or a shared helper in tests/), so the suite runs the same once they are renamed.
# A line that is about the literal itself carries the marker comment.
TEST_NAME_MARK = "kit-name literal"
_TEST_NAME = re.compile(r'crav1-2|"v2"')


def test_name_problems(kit):
    """A 2.0 test module line that spells crav1-2 or "v2" without the marker comment."""
    out = []
    for path in sorted(glob.glob(os.path.join(kit, _engine_rel(kit, "tests", "test_*.py")))):
        rel = os.path.relpath(path, kit).replace(os.sep, "/")
        with open(path, encoding="utf-8") as handle:
            for lineno, line in enumerate(handle, 1):
                match = _TEST_NAME.search(line)
                if match and TEST_NAME_MARK not in line:
                    out.append(f"{rel}:{lineno}: spells {match.group(0)}; read it from crav1_2/names.py or a "
                               f"tests/ helper, or mark a line about the literal with `# {TEST_NAME_MARK}` "
                               "(2.0.0-alpha.48)")
    return out


# 2.0 card wording (C003): every `Card:` block in a 2.0 skill or reference, and the cards the engine prints for
# link-notes (batch and closing yes), review-pr (the fix plan, with and without a posted promise), fix-bug and
# update-kit, are checked by the engine's own rules (crav1_2/cards.py, text_problems): no brackets or kit terms in
# the question, one question, at least two options, Recommended first, no self-correcting or type-elsewhere option,
# a hint on a typed change, a write that says where it lands, no Recommended option on a "What did" card, no script
# word in a label, and a card that leads with keeping a promise a posted reply made.
def _engine_modules(kit, *names_):
    folder = os.path.join(kit, engine_dir(kit))
    if not os.path.isfile(os.path.join(folder, "crav1_2", "cards.py")):
        return None
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import importlib  # noqa: PLC0415

    return [importlib.import_module(f"crav1_2.{name}") for name in names_]


def engine_sample_cards(kit):
    """(where, text) for each card the engine prints that kit-lint checks."""
    found = _engine_modules(kit, "cards", "review_threads", "build_cause", "update")
    if found is None:
        return []
    cards, threads, cause, update = found
    items = [{"id": "C-0001", "issue": "Silent gap: the feed moves", "options": ["add-pointer", "skip"],
              "recommendation": "add-pointer", "why": "F-0001 cited in the note"},
             {"id": "C-0002", "issue": "2 open questions with a matched answer", "options": ["close-all", "skip"],
              "recommendation": "close-all", "why": "F-0002 cited in the note"}]
    rows = [{"thread": "104", "kind": "fix", "why": "open", "place": "src/a.py:3", "text": "Name it."}]
    promised = [{**rows[0], "promise": "I will rename it."}]
    return [
        ("crav1_2/cards.py batch_card", cards.batch_card(items, ["specs/feed/spec.md", "events.jsonl"],
                                                          one_by_one="shows each card in turn.")),
        ("crav1_2/cards.py closing_card", cards.closing_card([{"file": "specs/feed/spec.md", "text": "A line."}],
                                                              change="change-something 1")),
        ("crav1_2/cards.py format_card", cards.format_card(cards.build_keep_card(["F-0001"]), why="it is quoted",
                                                           preamble="")),
        ("crav1_2/review_threads.py plan_card", threads.plan_card(rows, "feat/feed")),
        ("crav1_2/review_threads.py plan_card, promised", threads.plan_card(promised, "feat/feed")),
        ("crav1_2/build_cause.py fix_card", cause.fix_card()),
        ("crav1_2/update.py install_card", update.install_card("2.0.0", True)),
    ]


def card_2_0_problems(kit):
    """C003: the wording of every 2.0 `Card:` block, in the skills and in the cards the engine prints."""
    found = _engine_modules(kit, "cards")
    if found is None:
        return []
    cards = found[0]
    out = []
    for path in sorted(glob.glob(os.path.join(kit, _engine_rel(kit, "skills/**/*.md")), recursive=True)):
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        for lineno, why in cards.text_problems(text):
            out.append(f"{os.path.relpath(path, kit)}:{lineno}: card wording: {why} (crav1_2/cards.py)")
    for where, text in engine_sample_cards(kit):
        out += [f"{where}: card wording: {why} (crav1_2/cards.py)" for _lineno, why in cards.text_problems(text)]
    return out


# C005: the run rules in the 2.0 skill text and engine code. A skill never tells the agent to change a file with an
# inline script (`python -c`, `python -` with a heredoc, `node -e`, or any heredoc), and neither a skill nor the engine
# uses /tmp as a portable path: the host temp directory is crav1_2/run_rules.py temp_dir().
_INLINE_SPAN = re.compile(r"`(?:python3?|py(?: -3)?)(?: -X utf8)? -(?:c\b|(?=[ `]))[^`]*`|`node -e\b[^`]*`")
_HEREDOC = re.compile(r"<<-?\s*['\"]?[A-Za-z_]+['\"]?")
_TMP_TEXT = re.compile(r"(?<![\w.~$/-])/tmp(?:/|\b)")
_TMP_CODE = re.compile(r"""["']/tmp(?:/|["'])""")


def run_rule_2_0_problems(kit):
    """C005: an inline edit script in a 2.0 skill, and /tmp as a path in a 2.0 skill or in engine code."""
    out = []
    texts = sorted(glob.glob(os.path.join(kit, _engine_rel(kit, "skills/**/*.md")), recursive=True))
    texts += sorted(glob.glob(os.path.join(kit, _engine_rel(kit, "agents/**/*.md")), recursive=True))
    for path in texts:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        rel = os.path.relpath(path, kit).replace(os.sep, "/")
        for lineno, line in enumerate(lines, 1):
            if _INLINE_SPAN.search(line) or _HEREDOC.search(line):
                out.append(f"{rel}:{lineno}: an inline script; change a kit file with the host's file edit tool "
                           "(C005, docs/running-scripts.md)")
            if _TMP_TEXT.search(line):
                out.append(f"{rel}:{lineno}: /tmp is not a portable path; use the host temp directory (C005)")
    for path in sorted(glob.glob(os.path.join(kit, _engine_rel(kit, "crav1_2/**/*.py")), recursive=True)):
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        rel = os.path.relpath(path, kit).replace(os.sep, "/")
        for lineno, line in enumerate(lines, 1):
            if _TMP_CODE.search(line):
                out.append(f"{rel}:{lineno}: /tmp is not a portable path; use run_rules.temp_dir() (C005)")
    return out


# C005 (1.222.0 for 1.x): a 2.0 reference over 6 KB, or a 2.0 skill whose first reads (its SKILL.md, the references
# it says to read first, and the reference its common word loads) are over 15 KB. A file already over when the check
# arrived is listed here, by the skill's short name (the folder name without its prefix, so the list holds after the
# swap-over renames the folders), and may not grow. Split a file by word and delete its row; never raise a number.
LOAD_BASELINE_2_0 = {
    "add-to-sot/references/capture.md": 7568,
    "add-to-sot/references/read-environment.md": 6168,
    "spec/references/link-notes.md": 6814,
    "walk/references/make-plan.md": 12197,
    "walk/references/questions.md": 7181,
}


def load_size_2_0_problems(kit, baseline=None):
    baseline = LOAD_BASELINE_2_0 if baseline is None else baseline
    out = []
    root = os.path.join(kit, _engine_rel(kit, "skills"))
    if not os.path.isdir(root):
        return out
    found = _engine_modules(kit, "measure", "names")
    measure, prefix = (found[0], found[1].SKILL_PREFIX) if found else (None, "")
    for skill in sorted(os.listdir(root)):
        folder = os.path.join(root, skill)
        if not os.path.isfile(os.path.join(folder, "SKILL.md")):
            continue
        short = skill[len(prefix):] if prefix and skill.startswith(prefix) else skill
        for path in sorted(glob.glob(os.path.join(folder, "references", "**", "*.md"), recursive=True)):
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            size = os.path.getsize(path)
            allowed = baseline.get(short + rel[len(skill):])
            if size > REF_MAX and allowed is None:
                out.append(f"{rel}: {size} bytes, over the 6 KB reference limit; move the rest into the word's own "
                           "reference (C005)")
            elif allowed is not None and size > allowed:
                out.append(f"{rel}: {size} bytes, grew past its baseline of {allowed}; split it by word (C005)")
        files = read_first_files(folder)
        # The 2.0 first load is the SKILL.md and the reference its common word loads (crav1_2/measure.py).
        with open(os.path.join(folder, "SKILL.md"), encoding="utf-8") as handle:
            common = measure.common_reference(handle.read()) if measure else None
        if common and common not in files and os.path.isfile(os.path.join(folder, common)):
            files.append(common)
        total = sum(os.path.getsize(os.path.join(folder, f)) for f in files)
        allowed = baseline.get(f"{short}/read-first")
        if total > READ_FIRST_MAX and (allowed is None or total > allowed):
            out.append(f"{skill}: the first reads ({', '.join(files)}) are {total} bytes, over 15 KB"
                       + (f" and past the baseline of {allowed}" if allowed is not None else "")
                       + "; load the rest only in the word that needs it (C005)")
    return out


def checks_2_0(kit):
    """The 2.0 checks: the parity ledger, the names, the content root, the test names, the card wording and the run
    rules (inline scripts, /tmp, and the load sizes)."""
    return [*ledger_problems(kit), *gate_block_problems(kit), *old_name_problems(kit), *content_root_problems(kit),
            *test_name_problems(kit), *card_2_0_problems(kit), *run_rule_2_0_problems(kit),
            *load_size_2_0_problems(kit)]


def main_2_0(kit):
    """The lint of a swapped kit root (2.0.0-alpha.48): only the 2.0 checks; the 1.x lint runs in v1/."""
    errs = checks_2_0(kit)
    for e in errs: print("FAIL  " + e)
    if os.path.isfile(os.path.join(kit, ledger_rel(kit))):
        print(ledger_gate_line(ledger_gate(kit)))
    print(f"kit lint (2.0 root): {len(errs)} problem(s)")
    return 1 if errs else 0


def main(argv):
    gate_mode, write_block = GATE_FLAG in argv[1:], WRITE_GATE_BLOCK_FLAG in argv[1:]
    argv = [arg for arg in argv if arg not in (GATE_FLAG, WRITE_GATE_BLOCK_FLAG)]
    kit = os.path.abspath(argv[1] if len(argv) > 1 else os.environ.get("KIT_DIR", "."))
    if write_block:
        return write_gate_block(kit)
    if gate_mode:
        return main_gate(kit)
    errs = []
    SK = os.path.join(kit, ".cursor", "skills", "crav1")
    if not os.path.isdir(SK) and engine_dir(kit) == "":
        return main_2_0(kit)  # a swapped kit root: the 1.x tree is in v1/
    skills = sorted(d for d in os.listdir(SK) if os.path.exists(os.path.join(SK, d, "SKILL.md")))
    for s in skills:
        root = os.path.join(SK, s)
        text = open(os.path.join(root, "SKILL.md"), encoding="utf-8").read()
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        if not m: errs.append(f"{s}: SKILL.md has no front matter"); continue
        fm = m.group(1)
        name = re.search(r"^name:\s*(\S+)", fm, re.M)
        if not name or name.group(1).strip("'\"") != s: errs.append(f"{s}: front matter name is {name.group(1) if name else 'missing'}, not the folder name")
        desc = re.search(r"^description:[ \t]*(.*(?:\n[ \t]+.*)*)", fm, re.M)
        if not desc or len(desc.group(1).strip()) < 40: errs.append(f"{s}: description missing or under 40 characters")
        elif not re.search(r"\b(use|when|after|before)\b", desc.group(1), re.I): print(f"WARN  {s}: description does not say when to use it")
        for md in [os.path.join(root, "SKILL.md")] + glob.glob(os.path.join(root, "references", "**", "*.md"), recursive=True):
            body = re.sub(r"```.*?```", "", open(md, encoding="utf-8").read(), flags=re.S)
            body = re.sub(r"`[^`\n]*`", "", body)
            for tgt in re.findall(r"\]\(([^)\s]+)\)", body):
                if re.match(r"^(https?:|mailto:|#|<|\{)", tgt) or "<" in tgt: continue
                p = os.path.normpath(os.path.join(os.path.dirname(md), tgt.split("#")[0]))
                if not os.path.exists(p) and not os.path.exists(os.path.join(root, tgt.split("#")[0])): errs.append(f"{os.path.relpath(md, kit)}: broken link {tgt}")
    y = os.path.join(kit, "docs", "reference", "skills.yaml")
    if os.path.exists(y):
        names, cur, budgets = [], None, {}
        for line in open(y, encoding="utf-8"):
            m = re.match(r"^- name: (\S+)", line)
            if m: cur = m.group(1); names.append(cur); continue
            m = re.match(r"^  prompt_budget: (\S+)", line)
            if m and cur: budgets[cur] = m.group(1)
        for n in sorted(set(skills) - set(names)): errs.append(f"skills.yaml: no entry for skill {n}")
        agents = {os.path.basename(a)[:-3] for a in glob.glob(os.path.join(kit, ".cursor", "agents", "**", "*.md"), recursive=True)}
        for n in sorted(set(names) - set(skills) - agents): errs.append(f"skills.yaml: entry {n} has no skill folder")
        for n in names:
            if n in budgets and not budgets[n].isdigit(): errs.append(f"skills.yaml: {n} prompt_budget is not a number ({budgets[n]})")
    else: errs.append("docs/reference/skills.yaml missing")
    def files(r): return sorted(os.path.relpath(os.path.join(a, f), r) for a, _, fs in os.walk(r) for f in fs if "__pycache__" not in a)
    for other in (os.path.join(kit, ".claude", "skills", "crav1"), os.path.join(kit, "plugins", "crav1", "skills")):
        if not os.path.isdir(other): continue
        for s in skills:
            if not os.path.isdir(os.path.join(other, s)): errs.append(f"{os.path.relpath(other, kit)}: no copy of {s}"); continue
            a, b = set(files(os.path.join(SK, s))), set(files(os.path.join(other, s)))
            if a != b: errs.append(f"{os.path.relpath(other, kit)}/{s}: files differ ({', '.join(sorted(a ^ b)[:3])})")
    errs.extend(bytecode_problems(kit))
    errs.extend(run_ending_problems(kit))
    errs.extend(dead_card_problems(kit))
    errs.extend(stray_next_problems(kit))
    errs.extend(run_next_only_problems(kit))
    errs.extend(prose_next_problems(kit))
    errs.extend(next_anywhere_problems(kit))
    errs.extend(ending_layout_problems(kit))
    errs.extend(card_wording_problems(kit))
    errs.extend(design_card_problems(kit))
    errs.extend(explain_tech_problems(kit))
    errs.extend(invocation_problems(kit))
    errs.extend(maintainer_tool_problems(kit))
    errs.extend(vendor_problems(kit))
    errs.extend(reply_draft_problems(kit))
    errs.extend(outcome_card_problems(kit))
    errs.extend(pr_regex_problems(kit))
    errs.extend(ending_rule_problems(kit))
    errs.extend(guided_step_problems(kit))
    errs.extend(chat_html_problems(kit))
    errs.extend(load_size_problems(kit))
    errs.extend(checks_2_0(kit))
    for e in errs: print("FAIL  " + e)
    if os.path.isfile(os.path.join(kit, ledger_rel(kit))):
        print(ledger_gate_line(ledger_gate(kit)))
    print(f"kit lint: {len(skills)} skills, {len(errs)} problem(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
