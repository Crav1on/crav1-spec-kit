"""Reviews (2.0.0-alpha.33, A4 D1 to D4, A5 D6): one fresh agent judges, scripts pick, pack, check and record.

The engine word is ``critique``; ``review`` stays the pull request review (``crav1_2.review``). The review skill's
words ``check-architecture``, ``check-security``, ``carte-blanche`` and ``check-plan`` run:

- ``critique target [<words>]``: which target the words name (A4 D2). No word is the system notes; a 2.0 spec
  slug is ``spec`` (refused when it is not a 2.0 spec or not active); a design topic is ``design``; a branch, a
  pull request the log knows or a commit range is ``change``. A word that names more than one shows one card;
  ``system``, ``spec <slug>``, ``design <topic>`` and ``change <ref>`` say which. Reads only.
- ``critique packet <check> [<target words>]``: the short input for one fresh agent, printed, never written. A
  plan check with no plan says so and builds nothing.
- ``critique record <check> [<target words>] [yes]``: the agent's JSON answer on stdin, every field checked by
  script. One bad field refuses the whole answer and writes nothing. With yes: one ``review.ran`` and one
  ``finding.recorded`` per finding, numbered and kept; a finding that ``blocks`` plan opens one
  ``question.opened`` that names its handle and holds it with ``question.held`` scope full (2.0.0-alpha.35, A4 D10).
- ``critique strike <FN-xxxx> why "<why>" [yes]``: the finding again, struck, with the reason.
- ``critique bring-back [<target words>] [<FN-xxxx>...] [yes]``: lists the struck findings; the picked ones are
  recorded kept again.
- ``critique keep-review <topic> <check> [yes]``: the review text stays in chat (A4 D4, D7); only this word writes
  it, to ``<design>/<topic>/reviews/<YYYY-MM-DD>-<check>.md``, and nothing else.

A security finding kept, struck or brought back rebuilds the generated ``system/security.md`` (``render_security``)
through the system notes' one writer.

``finding.closed`` is written by no word here: the shared close-check of 2.0.0-alpha.38 closes a kept security
finding once it is both verified and merged (owner decision 2026-12-21, point 6).
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import ids, names
from crav1_2 import view_model as vm
from crav1_2.errors import EngineError
from crav1_2.event_types import SEVERITIES

# The skill word, the check it records (review.ran check), and the agent that judges it.
CHECKS = {
    "check-architecture": "architecture",
    "check-security": "security",
    "carte-blanche": "carte-blanche",
    "check-plan": "plan",
}
WORD_OF_CHECK = {check: word for word, check in CHECKS.items()}
AGENTS = {
    "architecture": "architecture-critic-agent",
    # An open critic run with no checklist (A5 D6): the architecture critic's agent, told to use none.
    "carte-blanche": "architecture-critic-agent",
    "security": "security-review-agent",
    "plan": "plan-review-agent",
}
TARGET_WORDS = ("system", "spec", "design", "change")
USAGE = ("critique target [<words>] | packet <check> [<words>] | record <check> [<words>] [yes] | "
         'strike <FN-xxxx> why "<why>" [yes] | bring-back [<words>] [<FN-xxxx>...] [yes] | '
         "keep-review <topic> <check> [yes]")
CHECKLISTS = {
    "architecture": (
        "Separate requirements (what the system does, observable) from decisions (how) from hunches (a "
        "preference with no reason given); quote each hunch.",
        "A decision record needs at least two real options at the same level; a preference with no alternative "
        "is not one.",
        "A diagram that does not match the text is a finding.",
        "Name risks and trade-offs in the structure: components, boundaries, data flow, failure.",
        "Stay on structure; other checks cover other ground.",
    ),
    "security": (
        "Read only trust, data and attack surface; read code only where it is a security decision.",
        "Each finding says what is wrong and, in where, the line or file that shows it.",
        "Say in plain words what would show the risk is gone; no exploit steps, payloads or attack procedures.",
        "When no risk is supported by what you read, return no findings.",
    ),
    "plan": (
        "Every acceptance check of the spec has a task, and every task traces to the spec through its covers.",
        "Each task is small and testable on its own, names its verify kinds in checks, and waits only on a real "
        "dependency.",
        "A task the spec does not ask for is scope drift.",
        "A defect in the spec is a finding with where naming spec.md; do not fix it in the plan.",
        "A finding that must be settled before planning goes on says blocks: plan.",
    ),
    "carte-blanche": (),
}
LINE_CAP = 240
PAGE_LINES = 200
PACKET_BYTES = 48 * 1024
MAX_FINDINGS = 30
TEXT_MAX = 600
WHERE_MAX = 200
REVIEW_MAX = 64 * 1024
_HANDLE = re.compile(r"^FN-[0-9A-HJKMNP-TV-Z]{4}$")
_PR = re.compile(r"^(?:#|pr|PR)?(\d{1,7})$")
_RANGE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._/~^-]{0,200})\.{2,3}([A-Za-z0-9][A-Za-z0-9._/~^-]{0,200})$")


def agent_name(check: str) -> str:
    """The installed agent file name of a check, without .md."""
    return names.SKILL_PREFIX + AGENTS[check]


def check_of(word: str) -> str:
    """The recorded check of a skill word (``check-architecture``) or of the check itself (``architecture``)."""
    if word in CHECKS:
        return CHECKS[word]
    if word in AGENTS:
        return word
    raise EngineError(f"Refused: {word} is not a review word. Words: {', '.join(CHECKS)}.")


# Reading -------------------------------------------------------------------------------------------------------


def _state(project: Path) -> dict:
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events, require_init  # noqa: PLC0415

    require_init(project)
    return fold_events(read_events(project))


def _event(kind: str, data: dict) -> dict:
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.ulid import ulid  # noqa: PLC0415

    return {"v": 1, "id": ulid(), "at": now_utc(), "by": "engine", "type": kind, "data": data}


def _cap(text: str) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= LINE_CAP else text[: LINE_CAP - 1].rstrip() + "…"


def _lines(text: str) -> list[dict]:
    """Every non-blank line with its number, capped, at most PAGE_LINES of them."""
    out = []
    for number, line in enumerate(text.splitlines(), 1):
        if line.strip():
            out.append({"line": number, "text": _cap(line)})
        if len(out) >= PAGE_LINES:
            break
    return out


def _read(path: Path) -> str | None:
    if not path.is_file() or path.is_symlink():
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None


# The target (A4 D2) ----------------------------------------------------------------------------------------------


def _system_pages(project: Path) -> list[str]:
    """The system notes pages, sorted; the generated security page is the findings' own view, so it is left out."""
    from crav1_2.names import SYSTEM_DIR  # noqa: PLC0415

    base = project / SYSTEM_DIR
    if not base.is_dir():
        return []
    skip = {f"{SYSTEM_DIR}/security.md"}
    return sorted(path.relative_to(project).as_posix() for path in base.rglob("*.md")
                  if path.is_file() and not path.is_symlink() and path.relative_to(project).as_posix() not in skip)


def _spec_match(project: Path, state: dict, word: str) -> dict | None:
    from crav1_2.paths import spec_rel  # noqa: PLC0415
    from crav1_2.schema import SPEC_SLUG  # noqa: PLC0415

    if not SPEC_SLUG.fullmatch(word):
        return None
    if word in vm.slices_by_slug(state) or (project / spec_rel(word)).is_file():
        return {"target": "spec", "ref": word}
    return None


def _spec_problem(project: Path, state: dict, slug: str) -> str | None:
    from crav1_2 import spec_lifecycle  # noqa: PLC0415
    from crav1_2.spec_new import not_2_0_reason  # noqa: PLC0415

    reason = not_2_0_reason(project, slug, state)
    if reason:
        return f"Refused: {reason}; a review reads 2.0 specs only."
    return spec_lifecycle.inactive_problem(state, slug, "a review")


def _design_match(state: dict, word: str) -> dict | None:
    from crav1_2 import design_views as dv  # noqa: PLC0415
    from crav1_2.design import resolve  # noqa: PLC0415

    try:
        design = resolve(state, word)
    except EngineError:
        return None
    if design is None:
        return None
    return {"target": "design", "ref": dv.slug(dv.topics(state)[design]["topic"]), "design": design}


def _change_match(project: Path, state: dict, word: str, repo_name: str | None) -> dict | None:
    """A pull request the log knows (by number), a branch, or a commit range, in the code repo."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415

    found = _PR.fullmatch(word)
    if found:
        number = int(found.group(1))
        for pr in sorted((state.get("prs") or {}).values(), key=lambda rec: rec.get("at", "")):
            if pr.get("number") == number and (pr.get("repo") or None) == repo_name:
                branch = (state.get("branches") or {}).get(pr.get("branch")) or {}
                if branch.get("name"):
                    return {"target": "change", "ref": f"pull request {number}", "branch": branch["name"],
                            "number": number}
        return None
    try:
        root, _name = sg.code_root(project, repo_name)
    except EngineError:
        return None
    ranged = _RANGE.fullmatch(word)
    if ranged:
        if all(sg.out(root, "rev-parse", "--verify", "-q", f"{end}^{{commit}}") for end in ranged.groups()):
            return {"target": "change", "ref": word, "range": word}
        return None
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,200}", word) or ".." in word:
        return None
    remote = sg.remote(root)
    for ref in (f"refs/heads/{word}", *([f"refs/remotes/{remote}/{word}"] if remote else [])):
        if sg.out(root, "rev-parse", "--verify", "-q", ref):
            return {"target": "change", "ref": word, "branch": word}
    return None


def pick_target(project: Path, words: list[str], repo_name: str | None = None) -> dict:
    """The one target the words name, or ``{"card": ...}`` when one word names more than one. Reads only."""
    state = _state(project)
    if not words or words == ["system"]:
        return {"target": "system", "ref": None, "state": state}
    if len(words) == 2 and words[0] in TARGET_WORDS[1:]:
        kind, word = words
        match = {"spec": lambda: _spec_match(project, state, word), "design": lambda: _design_match(state, word),
                 "change": lambda: _change_match(project, state, word, repo_name)}[kind]()
        if match is None:
            raise EngineError(f"Refused: {word} is not a {kind} target here.")
        return _settled(project, state, match)
    if len(words) != 1:
        raise EngineError(f"Refused: name one target: a spec slug, a design topic, a branch, a pull request or a "
                          f"commit range, or none for the system notes. Words: `{USAGE}`.")
    word = words[0]
    matches = [found for found in (_spec_match(project, state, word), _design_match(state, word),
                                   _change_match(project, state, word, repo_name)) if found]
    if not matches:
        raise EngineError(f"Refused: {word} names no spec, design topic, branch, pull request or commit range. "
                          "With no word the review reads the system notes.")
    if len(matches) > 1:
        return {"card": _target_card(word, matches), "matches": matches, "state": state}
    return _settled(project, state, matches[0])


def _settled(project: Path, state: dict, match: dict) -> dict:
    if match["target"] == "spec":
        problem = _spec_problem(project, state, match["ref"])
        if problem:
            raise EngineError(problem)
    return {**match, "state": state}


def _target_card(word: str, matches: list[dict]) -> str:
    """One card when one word names more than one target. The answer is the kind word before the same word."""
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    what = {"spec": lambda m: f"review the spec {m['ref']} ({spec_rel(m['ref'])})",
            "design": lambda m: f"review the design topic {m['ref']}",
            "change": lambda m: f"review the change {m['ref']} (the diff against its base)"}
    lines = [f"Card: {word} names {len(matches)} targets. Which one should the review read?"]
    for match in matches:
        lines.append(f"- **{match['target']}** (`{match['target']} {word}`): {what[match['target']](match)}. "
                     "Undo: nothing is written until the findings are shown.")
    lines.append("Missing fact: only you know which one you meant.")
    return "\n".join(lines) + "\n"


def target_word(project: Path, args: list[str]) -> dict:
    """``critique target [<words>]``: which target the words name. Reads only."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415

    words, repo_name = sg.take_repo(list(args))
    picked = pick_target(project, words, repo_name)
    picked.pop("state", None)
    if "card" in picked:
        return {"wrote": False, "card_text": picked["card"], "matches": picked["matches"]}
    return {"wrote": False, **picked, "text": f"Target: {_shown(picked)}.\n"}


def _shown(target: dict) -> str:
    return target["target"] if not target.get("ref") else f"{target['target']} {target['ref']}"


# The packet ---------------------------------------------------------------------------------------------------


def _already(state: dict, check: str, target: dict) -> list[dict]:
    """The findings this check already recorded on this target: kept ones are not repeated, struck ones carry why."""
    rows = []
    for rec in _findings_on(state, target, check):
        rows.append({"handle": ids.handle(rec["finding"]), "severity": rec.get("severity"), "text": rec.get("text"),
                     "state": rec.get("state"), **({"why": rec["why"]} if rec.get("why") else {})})
    return rows


def _findings_on(state: dict, target: dict, check: str | None = None) -> list[dict]:
    reviews = state.get("reviews") or {}
    out = []
    for rec in (state.get("findings") or {}).values():
        run = reviews.get(rec.get("review")) or {}
        # A pull request review's run (target pr, 2.0.0-alpha.39) is on the same change as its pull request.
        same = run.get("target") == target["target"] or (run.get("target") == "pr" and target["target"] == "change")
        if not same or (run.get("ref") or None) != (target.get("ref") or None):
            continue
        if check is not None and run.get("check") != check:
            continue
        out.append(rec)
    return sorted(out, key=lambda rec: (rec.get("first_at") or "", rec.get("position", 0), rec["finding"]))


def _read_target(project: Path, state: dict, check: str, target: dict, repo_name: str | None) -> dict:
    kind = target["target"]
    if kind == "system":
        pages = _system_pages(project)
        if not pages:
            from crav1_2 import words as wt  # noqa: PLC0415

            raise EngineError("Refused: the system notes hold no page yet; there is nothing to review. Capture the "
                              f"system picture first: `{wt.command('add-to-sot', 'system-picture')}`.")
        return {"pages": [{"path": rel, "lines": _lines(_read(project / rel) or "")} for rel in pages]}
    if kind == "spec":
        return _read_spec(project, state, check, target["ref"])
    if kind == "design":
        from crav1_2 import design_views as dv  # noqa: PLC0415

        out = {"topic": target["ref"], "status": _lines(dv.current_status(state, target["design"]))}
        # The topic's linked spec (2.0.0-alpha.40): carte blanche at the first run reads the topic and its spec.
        linked = (dv.topics(state)[target["design"]] or {}).get("slice")
        slug = next((rec["slug"] for rec in (state.get("slices") or {}).values()
                     if rec.get("slice") == linked and rec.get("slug")), None) if linked else None
        if slug:
            from crav1_2.finder_input import spec_lines  # noqa: PLC0415
            from crav1_2.paths import spec_rel  # noqa: PLC0415

            text = _read(project / spec_rel(slug))
            if text is not None:
                out["spec"] = spec_rel(slug)
                out["spec_lines"] = [{"section": row["section"], "line": row["line"], "text": _cap(row["text"])}
                                     for row in spec_lines(text)]
        return out
    return _read_change(project, target, repo_name)


def _read_spec(project: Path, state: dict, check: str, slug: str) -> dict:
    from crav1_2.finder_input import spec_lines  # noqa: PLC0415
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    spec = [{"section": row["section"], "line": row["line"], "text": _cap(row["text"])}
            for row in spec_lines(_read(project / spec_rel(slug)) or "")]
    out = {"spec": spec_rel(slug), "spec_lines": spec}
    if check == "plan":
        out["plan"] = spec_rel(slug, "plan.md")
        out["plan_lines"] = _lines(_read(project / spec_rel(slug, "plan.md")) or "")
        rec = vm.slices_by_slug(state).get(slug) or {}
        handles = vm.task_handles(state)
        # step, covers, checks and files since 2.0.0-alpha.36: the reviewer traces each task by its covers.
        out["tasks"] = [{"task": handles.get(task["task"], ids.handle(task["task"])), "label": task.get("label"),
                         "after": [handles.get(other, ids.handle(other)) for other in task.get("after_tasks") or []],
                         **{key: task[key] for key in ("step", "covers", "checks", "files") if task.get(key)}}
                        for task in vm.slice_tasks(state, rec.get("slice", "")) if not task.get("removed")]
    return out


def _read_change(project: Path, target: dict, repo_name: str | None) -> dict:
    from crav1_2 import ship_git as sg  # noqa: PLC0415

    root, _name = sg.code_root(project, repo_name)
    if target.get("range"):
        span = target["range"]
    else:
        base = sg.default_branch(root, sg.remote(root))
        remote = sg.remote(root)
        head = target["branch"]
        if not sg.out(root, "rev-parse", "--verify", "-q", f"refs/heads/{head}") and remote:
            head = f"{remote}/{head}"
        if not sg.out(root, "rev-parse", "--verify", "-q", f"refs/heads/{base}") and remote:
            base = f"{remote}/{base}"
        span = f"{base}...{head}"
    subjects = sg.out(root, "log", "--format=%s", "--max-count=50", span.replace("...", ".."))
    stat = sg.out(root, "diff", "--stat", span)
    diff = sg.out(root, "diff", span)
    cut = len(diff.encode("utf-8")) > PACKET_BYTES
    if cut:
        diff = diff.encode("utf-8")[:PACKET_BYTES].decode("utf-8", "ignore")
    return {"range": span, "commits": [_cap(line) for line in subjects.splitlines() if line.strip()],
            "stat": stat.splitlines(), "diff": diff, "diff_cut": cut}


ANSWER_SHAPE = {
    "check": "the check named above",
    "target": "the target named above",
    "ref": "the ref named above, when there is one",
    "findings": [{"severity": " or ".join(SEVERITIES), "text": "one line: what is wrong",
                  "where": "optional: the file, section or line", "blocks": "optional: plan"}],
    "review": "optional: the full review text, shown in chat only",
}


def packet_word(project: Path, args: list[str]) -> dict:
    """``critique packet <check> [<target words>]``: the short input for one fresh agent. Writes nothing."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415

    words, repo_name = sg.take_repo(list(args))
    if not words:
        raise EngineError(f"Refused: packet takes a check first. Words: {', '.join(CHECKS)}.")
    check = check_of(words[0])
    target = pick_target(project, words[1:], repo_name)
    if "card" in target:
        return {"wrote": False, "card_text": target["card"], "matches": target["matches"]}
    state = target.pop("state")
    no_plan = _no_plan(project, check, target)
    if no_plan:
        return no_plan
    packet = {"check": check, "target": target["target"], **({"ref": target["ref"]} if target.get("ref") else {}),
              "agent": agent_name(check), "checklist": list(CHECKLISTS[check]),
              "read": _read_target(project, state, check, target, repo_name),
              "already": _already(state, check, target), "answer": ANSWER_SHAPE}
    if check == "carte-blanche":
        packet["mode"] = "carte blanche: no checklist; say what you see"
    return {"wrote": False, "packet": packet,
            "text": (f"Packet for {agent_name(check)} on {_shown(target)}. Hand it to one fresh agent; it reads only "
                     "this packet and returns the answer shape. Wrote nothing.\n")}


def _no_plan(project: Path, check: str, target: dict) -> dict | None:
    """``check-plan`` reads a spec's plan; with none it says so and builds nothing."""
    if check != "plan":
        return None
    if target["target"] != "spec":
        raise EngineError("Refused: check-plan reads a spec's plan; name the spec slug.")
    from crav1_2 import words as wt  # noqa: PLC0415
    from crav1_2.paths import spec_rel  # noqa: PLC0415

    slug = target["ref"]
    if (project / spec_rel(slug, "plan.md")).is_file():
        return None
    return {"wrote": False, "packet": None, "slug": slug,
            "text": f"No plan exists yet for {slug} ({spec_rel(slug, 'plan.md')}); check-plan has nothing to read. "
                    "Built nothing and wrote nothing.\n",
            "ending": wt.run_next("A plan comes first; make it:", "walk", "make-plan", slug)}


# The checked answer -------------------------------------------------------------------------------------------


def _bad(where: str, what: str) -> EngineError:
    return EngineError(f"Refused: the agent's answer has a bad field: {where} {what}. The whole answer is refused "
                       "and nothing was written.")


def _one_line(value: object, where: str, cap: int) -> str:
    if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value or "\x00" in value:
        raise _bad(where, "must be one non-empty line")
    if len(value) > cap:
        raise _bad(where, f"is longer than {cap} characters")
    return " ".join(value.split())


def check_answer(answer: object, check: str, target: dict) -> dict:
    """Every field of the agent's answer, checked by script. A missing or bad field refuses the whole answer."""
    if not isinstance(answer, dict) or not answer:
        raise _bad("the answer", "must be one JSON object: check, target, ref, findings and optional review")
    extra = sorted(set(answer) - {"check", "target", "ref", "findings", "review"})
    if extra:
        raise _bad(extra[0], "is not a field of the answer")
    for key in ("check", "target", "findings"):
        if key not in answer:
            raise _bad(key, "is missing")
    if answer["check"] != check:
        raise _bad("check", f"must be {check}")
    if answer["target"] != target["target"]:
        raise _bad("target", f"must be {target['target']}")
    ref = target.get("ref")
    if ref and answer.get("ref") != ref:
        raise _bad("ref", f"must be {ref}")
    if not ref and "ref" in answer:
        raise _bad("ref", "must be left out for the system notes")
    findings = answer["findings"]
    if not isinstance(findings, list) or len(findings) > MAX_FINDINGS:
        raise _bad("findings", f"must be a list of at most {MAX_FINDINGS}")
    out, seen = [], set()
    for number, row in enumerate(findings, 1):
        at = f"findings[{number}]"
        if not isinstance(row, dict):
            raise _bad(at, "must be an object")
        extra = sorted(set(row) - {"severity", "text", "where", "blocks"})
        if extra:
            raise _bad(f"{at}.{extra[0]}", "is not a field of a finding")
        if row.get("severity") not in SEVERITIES:
            raise _bad(f"{at}.severity", f"must be one of: {', '.join(SEVERITIES)}")
        text = _one_line(row.get("text"), f"{at}.text", TEXT_MAX)
        if text.casefold() in seen:
            raise _bad(f"{at}.text", "repeats an earlier finding")
        seen.add(text.casefold())
        clean = {"severity": row["severity"], "text": text}
        if "where" in row:
            clean["where"] = _one_line(row["where"], f"{at}.where", WHERE_MAX)
        if "blocks" in row:
            if row["blocks"] != "plan":
                raise _bad(f"{at}.blocks", "must be plan when it is given")
            clean["blocks"] = "plan"
        out.append(clean)
    review = answer.get("review")
    if review is not None and (not isinstance(review, str) or not review.strip() or len(review) > REVIEW_MAX
                               or "\x00" in review):
        raise _bad("review", f"must be text of at most {REVIEW_MAX} characters")
    return {"findings": out, "review": review}


def _numbered(rows: list[dict], handles: list[str] | None = None) -> str:
    if not rows:
        return "No findings.\n"
    lines = []
    for number, row in enumerate(rows, 1):
        handle = f"{handles[number - 1]} " if handles else ""
        where = f" ({row['where']})" if row.get("where") else ""
        blocks = " Blocks planning." if row.get("blocks") == "plan" else ""
        lines.append(f"{number}. {handle}[{row['severity']}] {row['text']}{where}{blocks}")
    return "\n".join(lines) + "\n"


def record_word(project: Path, args: list[str], answer: dict) -> dict:
    """``critique record <check> [<target words>] [yes]``: check the answer; with yes, record it, all kept."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415

    words, repo_name = sg.take_repo(list(args))
    words, yes = _take_yes(words)
    if not words:
        raise EngineError(f"Refused: record takes a check first. Words: {', '.join(CHECKS)}.")
    word = words[0] if words[0] in CHECKS else WORD_OF_CHECK.get(words[0], words[0])
    check = check_of(words[0])
    target = pick_target(project, words[1:], repo_name)
    if "card" in target:
        return {"wrote": False, "card_text": target["card"], "matches": target["matches"]}
    state = target.pop("state")
    no_plan = _no_plan(project, check, target)
    if no_plan:
        return no_plan
    checked = check_answer(answer, check, target)
    rows = checked["findings"]
    target_args = _target_args(target)
    head = f"{WORD_OF_CHECK[check]} on {_shown(target)}"
    if not yes:
        return {"wrote": False, "findings": rows,
                "text": (f"Would record {len(rows)} finding{'s' if len(rows) != 1 else ''} of {head}, every one "
                         f"kept:\n{_numbered(rows)}Wrote nothing.\n"),
                "ending": _review_next("Say yes to record exactly these; the skill adds yes to the same words:",
                                       word, *target_args)}
    review = ids.new_id("review")
    run = {"review": review, "check": check, "target": target["target"],
           **({"ref": target["ref"]} if target.get("ref") else {}), "agent": agent_name(check)}
    events = [_event("review.ran", run)]
    handles, questions = [], []
    for row in rows:
        finding = ids.new_id("finding")
        handles.append(ids.handle(finding))
        events.append(_event("finding.recorded", {"finding": finding, "review": review, **row, "state": "kept"}))
        if row.get("blocks") == "plan":
            question = _blocking_question(state, target, finding, row["text"])
            questions.append(ids.handle(question["question"]))
            events.append(_event("question.opened", question))
            # The hold (2.0.0-alpha.35, A4 D10): a finding that blocks planning holds the whole spec.
            events.append(_event("question.held", {"question": question["question"], "scope": "full"}))
    append_events(project, events)
    paths = _after_write(project, check)
    extra = (f"Opened {len(questions)} question{'s' if len(questions) != 1 else ''} for the finding"
             f"{'s' if len(questions) != 1 else ''} that block planning: {', '.join(questions)}.\n"
             if questions else "")
    return {"wrote": True, "review": review, "handles": handles, "questions": questions, "paths": paths,
            "appended": [event["type"] for event in events], "findings": rows,
            "text": (f"Recorded {len(rows)} finding{'s' if len(rows) != 1 else ''} of {head}, every one kept:\n"
                     f"{_numbered(rows, handles)}{extra}"
                     + ('Strike one with `strike FN-xxxx why "..."`.\n' if rows else "")),
            "ending": _after_record(check, target, bool(rows))}


def _blocking_question(state: dict, target: dict, finding: str, text: str) -> dict:
    data = {"question": ids.new_id("question"), "text": f"Finding {ids.handle(finding)} blocks planning: {text}"}
    if target["target"] == "spec":
        rec = vm.slices_by_slug(state).get(target["ref"]) or {}
        if rec.get("slice"):
            data["slice"] = rec["slice"]
    if target["target"] == "design":
        data["design"] = target["design"]
    return data


def _target_args(target: dict) -> list[str]:
    if target["target"] == "system":
        return []
    if target["target"] == "change" and target.get("number"):
        return [f"pr{target['number']}"]
    return [target["ref"]]


def _take_yes(words: list[str]) -> tuple[list[str], bool]:
    yes = bool(words) and words[-1] == "yes"
    return (words[:-1] if yes else words), yes


# Endings (decision 11) ----------------------------------------------------------------------------------------


def _review_next(why: str, word: str, *args: str) -> str:
    """One Run next that names a built review word from the words table."""
    from crav1_2 import words as wt  # noqa: PLC0415

    return wt.run_next(why, "review", word, *args)


def _after_record(check: str, target: dict, any_kept: bool) -> str:
    """Where the kept findings go next. The architecture ending never names another check (decision 11)."""
    from crav1_2 import words as wt  # noqa: PLC0415

    if not any_kept:
        return "Run next: nothing needed now.\n"
    slug = target.get("ref")
    if check == "plan":
        return wt.run_next_1x("The plan findings are not walked yet:", "crav1-tighten-plan", slug)
    if target["target"] == "spec":
        return wt.run_next_1x("The kept findings are not walked into the spec yet:", "crav1-tighten-spec", slug)
    if target["target"] == "design":
        return wt.run_next("Take the kept findings into the design session:", "design", None, slug)
    if target["target"] == "change" and target.get("number"):
        return wt.run_next("Take the kept findings into the pull request review:", "review-pr", "review-pr",
                           str(target["number"]))
    return wt.run_next("Take the kept findings into a design session:", "design")


# strike and bring-back ----------------------------------------------------------------------------------------


def _find(state: dict, word: str) -> dict:
    findings = state.get("findings") or {}
    if ids.is_id(word, "finding"):
        rec = findings.get(word)
    else:
        text = word.upper()
        if not _HANDLE.fullmatch(text):
            raise EngineError(f"Refused: {word} is not a finding handle like FN-1JA6.")
        hits = [rec for fid, rec in findings.items() if ids.handle(fid) == text and not rec.get("missing")]
        if len(hits) > 1:
            raise EngineError(f"Refused: {len(hits)} findings share {text}. Name one by its id: "
                              + ", ".join(sorted(rec["finding"] for rec in hits)) + ".")
        rec = hits[0] if hits else None
    if not rec or rec.get("missing"):
        raise EngineError(f"Refused: the log has no finding {word}.")
    return rec


def _again(rec: dict, state_word: str, why: str | None) -> dict:
    # kind (2.0.0-alpha.39) stays on the record, so a struck pull request finding comes back as one.
    data = {key: rec[key] for key in ("finding", "review", "severity", "text", "where", "blocks", "kind")
            if rec.get(key)}
    data["state"] = state_word
    if why:
        data["why"] = why
    return _event("finding.recorded", data)


def strike_word(project: Path, args: list[str]) -> dict:
    """``critique strike <FN-xxxx> why "<why>" [yes]``: the finding recorded again, struck, with the reason."""
    from crav1_2.repo import append_events  # noqa: PLC0415
    from crav1_2.spec_lifecycle import take_why  # noqa: PLC0415

    words, why = take_why(list(args))
    words, yes = _take_yes(words)
    if len(words) != 1 or not why:
        raise EngineError('Refused: strike takes one finding and why, as in `strike FN-1JA6 why "Covered by the '
                          'gateway limit"`.')
    state = _state(project)
    rec = _find(state, words[0])
    handle = ids.handle(rec["finding"])
    if rec.get("state") == "struck":
        raise EngineError(f"Refused: {handle} is already struck. Bring it back with bring-back.")
    if rec.get("closed"):
        raise EngineError(f"Refused: {handle} is closed; a closed finding is not struck.")
    run = (state.get("reviews") or {}).get(rec["review"]) or {}
    what = f"strike {handle} [{rec['severity']}] {rec['text']}, because: {why}. append finding.recorded (struck).\n"
    if not yes:
        return {"wrote": False, "finding": rec["finding"], "text": "Would " + what + "Wrote nothing.\n",
                "ending": _review_next("Say yes to strike it; the skill adds yes to the same words:",
                                       WORD_OF_CHECK.get(run.get("check"), "carte-blanche"), "strike", handle,
                                       f'why "{why}"')}
    append_events(project, [_again(rec, "struck", why)])
    _after_write(project, run.get("check"))
    target = {"target": run.get("target"), "ref": run.get("ref")}
    return {"wrote": True, "finding": rec["finding"], "appended": ["finding.recorded"],
            "text": "Did: " + what.replace("append ", "appended ", 1),
            "ending": _review_next("A struck finding comes back with bring-back:",
                                   WORD_OF_CHECK.get(run.get("check"), "carte-blanche"), *_bring_args(target),
                                   "bring-back")}


def _bring_args(target: dict) -> list[str]:
    if target.get("target") in (None, "system"):
        return []
    ref = target.get("ref") or ""
    found = re.fullmatch(r"pull request (\d+)", ref)
    return [f"pr{found.group(1)}" if found else ref]


def bring_back_word(project: Path, args: list[str]) -> dict:
    """``critique bring-back [<target words>] [<FN-xxxx>...] [yes]``: list the struck findings; re-keep the picks."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415
    from crav1_2.repo import append_events  # noqa: PLC0415

    words, repo_name = sg.take_repo(list(args))
    words, yes = _take_yes(words)
    picks = [word for word in words if _HANDLE.fullmatch(word.upper()) or ids.is_id(word, "finding")]
    rest = [word for word in words if word not in picks]
    target = pick_target(project, rest, repo_name)
    if "card" in target:
        return {"wrote": False, "card_text": target["card"], "matches": target["matches"]}
    state = target.pop("state")
    struck = [rec for rec in _findings_on(state, target) if rec.get("state") == "struck"]
    listed = "".join(f"- {ids.handle(rec['finding'])} [{rec['severity']}] {rec['text']} (struck: {rec.get('why')})\n"
                     for rec in struck)
    if not picks:
        text = (f"Struck findings on {_shown(target)} ({len(struck)}):\n{listed}" if struck
                else f"No struck finding on {_shown(target)}.\n")
        out = {"wrote": False, "struck": [ids.handle(rec["finding"]) for rec in struck],
               "text": text + "Wrote nothing.\n"}
        if struck:
            run = (state.get("reviews") or {}).get(struck[0]["review"]) or {}
            out["ending"] = _review_next("Pick the ones to keep again; type their handles after bring-back:",
                                         WORD_OF_CHECK.get(run.get("check"), "carte-blanche"),
                                         *_target_args(target), "bring-back", ids.handle(struck[0]["finding"]))
        return out
    chosen = []
    for word in picks:
        rec = _find(state, word)
        if rec not in struck:
            raise EngineError(f"Refused: {ids.handle(rec['finding'])} is not a struck finding on {_shown(target)}.")
        if rec not in chosen:
            chosen.append(rec)
    what = "".join(f"- {ids.handle(rec['finding'])} [{rec['severity']}] {rec['text']}\n" for rec in chosen)
    if not yes:
        run = (state.get("reviews") or {}).get(chosen[0]["review"]) or {}
        return {"wrote": False, "picked": [ids.handle(rec["finding"]) for rec in chosen],
                "text": f"Would keep again ({len(chosen)}), appending finding.recorded (kept) for each:\n{what}"
                        "Wrote nothing.\n",
                "ending": _review_next("Say yes to keep them again; the skill adds yes to the same words:",
                                       WORD_OF_CHECK.get(run.get("check"), "carte-blanche"), *_target_args(target),
                                       "bring-back", *[ids.handle(rec["finding"]) for rec in chosen])}
    append_events(project, [_again(rec, "kept", None) for rec in chosen])
    for check in sorted({((state.get("reviews") or {}).get(rec["review"]) or {}).get("check") or "" for rec in chosen}):
        _after_write(project, check)
    return {"wrote": True, "picked": [ids.handle(rec["finding"]) for rec in chosen],
            "appended": ["finding.recorded"] * len(chosen),
            "text": f"Kept again ({len(chosen)}):\n{what}", "ending": "Run next: nothing needed now.\n"}


def _after_write(project: Path, check: str | None) -> list[str]:
    """After a security finding changed: rebuild the security page, whether views are on or not."""
    if check != "security":
        return []
    from crav1_2.generated import SECURITY_VIEW  # noqa: PLC0415
    from crav1_2.view_run import log_tip, view_state, write_views  # noqa: PLC0415

    return write_views(project, view_state(project), upto=log_tip(project), only={SECURITY_VIEW})["wrote"]


# The security page (crav1/sot/system/security.md) -------------------------------------------------------------


def security_findings(state: dict) -> list[dict]:
    """The kept security findings, open first (oldest first), then closed (by when they closed)."""
    reviews = state.get("reviews") or {}
    kept = [rec for rec in (state.get("findings") or {}).values()
            if rec.get("state") == "kept" and (reviews.get(rec.get("review")) or {}).get("check") == "security"]
    open_rows = sorted((rec for rec in kept if not rec.get("closed")),
                       key=lambda rec: (rec.get("first_at") or "", rec.get("position", 0), rec["finding"]))
    closed = sorted((rec for rec in kept if rec.get("closed")),
                    key=lambda rec: (rec["closed"].get("at") or "", rec["finding"]))
    return open_rows + closed


def has_security(state: dict) -> bool:
    """A security review ran, so the page exists (it may list none kept)."""
    return any(rec.get("check") == "security" for rec in (state.get("reviews") or {}).values())


def render_security(state: dict) -> str:
    """The security page body: each kept finding with its handle, severity, target and day."""
    reviews = state.get("reviews") or {}
    rows = security_findings(state)
    lines = ["# Security", "", "The kept findings of the security review, from the log. A finding closes once it is "
             "both verified and merged.", ""]

    def cell(text: object) -> str:
        return str(text or "").replace("|", "\\|")

    def target(rec: dict) -> str:
        run = reviews.get(rec.get("review")) or {}
        return _shown({"target": run.get("target"), "ref": run.get("ref")})

    for title, part in (("Open", [rec for rec in rows if not rec.get("closed")]),
                        ("Closed", [rec for rec in rows if rec.get("closed")])):
        lines += [f"## {title}", ""]
        if not part:
            lines += ["(none)", ""]
            continue
        head = "| Finding | Severity | Target | Day | What |" if title == "Open" else \
            "| Finding | Severity | Target | Day | What | Closed |"
        lines += [head, "| --- " * head.count(" | ") + "| --- |"]
        for rec in part:
            what = cell(rec.get("text")) + (f" ({cell(rec['where'])})" if rec.get("where") else "")
            row = [ids.handle(rec["finding"]), cell(rec.get("severity")), cell(target(rec)),
                   vm.day(rec.get("first_at")), what]
            if title == "Closed":
                row.append(f"{vm.day(rec['closed'].get('at'))}: {cell(rec['closed'].get('how'))}")
            lines.append("| " + " | ".join(row) + " |")
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


# keep-review: the review text, kept only when asked (A4 D4, D7) ------------------------------------------------


def keep_review_word(project: Path, args: list[str], payload: dict) -> dict:
    """``critique keep-review <topic> <check> [yes]``: the full review text on stdin (``{"text": ...}``), written to
    ``<design>/<topic>/reviews/<YYYY-MM-DD>-<check>.md`` and nothing else. Without yes it writes nothing."""
    from datetime import datetime, timezone  # noqa: PLC0415

    from crav1_2.names import DESIGN_DIR  # noqa: PLC0415
    from crav1_2.paths import guarded_write  # noqa: PLC0415
    from crav1_2.redact import redact_text  # noqa: PLC0415
    from crav1_2.repo import require_init  # noqa: PLC0415
    from crav1_2.schema import SPEC_SLUG  # noqa: PLC0415

    words, yes = _take_yes(list(args))
    if len(words) != 2:
        raise EngineError("Refused: keep-review takes a topic and a check, as in `keep-review gateway-choice "
                          "check-security`, with the review text on stdin.")
    topic, check = words[0], check_of(words[1])
    if not SPEC_SLUG.fullmatch(topic):
        raise EngineError(f"Refused: {topic} is not a topic slug like gateway-choice.")
    require_init(project)
    text = (payload or {}).get("text")
    if set(payload or {}) - {"text"} or not isinstance(text, str) or not text.strip() or len(text) > REVIEW_MAX \
            or "\x00" in text:
        raise EngineError(f"Refused: keep-review reads {{\"text\": \"<the full review>\"}} on stdin, at most "
                          f"{REVIEW_MAX} characters.")
    clean, kinds = redact_text(text)
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    folder = f"{DESIGN_DIR}/{topic}/reviews"
    rel, number = f"{folder}/{day}-{check}.md", 1
    while (project / rel).exists():
        number += 1
        rel = f"{folder}/{day}-{check}-{number}.md"
    body = clean.rstrip("\n") + "\n"
    redacted = f" {len(kinds)} secret{'s' if len(kinds) != 1 else ''} redacted." if kinds else ""
    if not yes:
        return {"wrote": False, "path": rel, "text": f"Would write the review text to {rel} and nothing else."
                f"{redacted} Wrote nothing.\n",
                "ending": _review_next("Say yes to keep it; the skill adds yes to the same words:",
                                       WORD_OF_CHECK[check], "keep-review", topic)}
    guarded_write(project, rel, body.encode("utf-8"))
    return {"wrote": True, "path": rel, "paths": [rel], "text": f"Wrote {rel}.{redacted}\n",
            "ending": "Run next: nothing needed now.\n"}


# The engine word ----------------------------------------------------------------------------------------------


def critique_word(project: Path, args: list[str], answer: dict | None = None) -> dict:
    """``critique target|packet|record|strike|bring-back ...``."""
    if not args:
        raise EngineError(f"Refused: critique takes a word. Words: `{USAGE}`.")
    word, rest = args[0], list(args[1:])
    if word == "target":
        return target_word(project, rest)
    if word == "packet":
        return packet_word(project, rest)
    if word == "record":
        return record_word(project, rest, answer or {})
    if word == "strike":
        return strike_word(project, rest)
    if word == "bring-back":
        return bring_back_word(project, rest)
    if word == "keep-review":
        return keep_review_word(project, rest, answer or {})
    raise EngineError(f"Refused: critique has no word {word}. Words: `{USAGE}`.")
