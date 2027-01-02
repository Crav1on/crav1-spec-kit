"""Cross-event checks. A schema problem is raised by the reader before this runs.

Ids, pointers, origin kind, and MUST-on-assumption are decided from the whole
log, so line order does not change the findings. The 1.x line byte check lives
in crav1_2.lines and the check-lines command. Scenario ids in a spec are
checked by crav1_2.scenarios (``lint_spec_scenarios``), which lint_repo adds, and
each spec's plan by the prod lint (``lint_repo_plans``, C071), and the project's folders by the folder lint
(``paths.folder_problems``, C001).

Every message names an item by its plain name first and its code after it,
through crav1_2.refs. A finding's ``id`` field keeps the bare code for search.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2.cards import card_problems
from crav1_2.event_types import CREATES
from crav1_2.fold import fold_events
from crav1_2.refs import names_for
from crav1_2.schema import DEC_ID, FACT_ID, ITEM_ID, must_on_assumption, origin_problem


def lint_events(events: list[dict], repo: Path | None = None) -> list[dict]:
    notes: dict[str, dict] = {}
    facts: set[str] = set()
    gaps: set[str] = set()
    cards: set[str] = set()
    decisions: set[str] = set()
    assumptions: set[str] = set()
    linked: set[str] = set()
    findings: list[dict] = []

    def add(code: str, message: str, ident: str | None = None) -> None:
        row = {"code": code, "message": message}
        if ident:
            row["id"] = ident
        findings.append(row)

    for event in events:
        data = event["data"]
        kind = event["type"]
        if kind == "note.added":
            notes[data["note"]] = data
        elif kind == "fact.cited":
            facts.add(data["fact"])
        elif kind == "gap.found":
            gaps.add(data["gap"])
        elif kind == "card.asked":
            cards.add(data["card"])
        elif kind in ("decision.recorded", "decision.made"):
            decisions.add(data["decision"])
        elif kind == "assumption.recorded":
            assumptions.add(data["assumption"])
        elif kind == "item.linked":
            linked.add(data["item"])

    state = fold_events(events)
    names = names_for(state=state)
    n = names.short
    held: dict[str, set[str]] = {}

    for event in events:
        data = event["data"]
        kind = event["type"]
        if kind == "note.extended":
            if data["note"] not in notes:
                add("unresolved-id", f"{n(data['note'])} is not a note.", data["note"])
        elif kind == "note.read":
            if data["note"] not in notes:
                add("unresolved-id", f"{n(data['note'])} is not a note.", data["note"])
        elif kind == "answer.matched":
            folded = state["notes"].get(data["note"])
            ids = {item["id"] for item in (folded or {}).get("passage_list") or []}
            if data["note"] not in notes:
                add("unresolved-id", f"{n(data['note'])} is not a note.", data["passage"])
            elif data["passage"] not in ids:
                add(
                    "unresolved-id",
                    f"{names.passage(data['note'], data['passage'])} is not in {n(data['note'])}.",
                    data["passage"],
                )
        elif kind == "question.held":
            held.setdefault(data["question"], set()).add(data["scope"])
        elif kind == "question.unheld":
            # 2.0.0-alpha.47: an unheld with a scope lifts that one hold, so the question must hold that scope.
            scopes = held.setdefault(data["question"], set())
            if "scope" in data:
                if data["scope"] not in scopes:
                    add("unresolved-id", f"{n(data['question'])} holds no {data['scope']} scope to lift.",
                        data["question"])
                scopes.discard(data["scope"])
            else:
                scopes.clear()
        elif kind == "fact.cited":
            _pointer(add, state["notes"], data, repo, names)
        elif kind == "gap.found":
            for fact in data["facts"]:
                if fact not in facts:
                    add("unresolved-id", f"{n(fact)} is not a cited fact.", data["gap"])
        elif kind == "card.asked":
            if data["gap"] not in gaps:
                add("unresolved-id", f"{n(data['gap'])} is not a gap.", data["card"])
            for fact in data.get("facts") or []:
                if fact not in facts:
                    add("unresolved-id", f"{n(fact)} is not a cited fact.", data["card"])
            for problem in card_problems(data):
                add("card-shape", problem, data["card"])
        elif kind == "decision.recorded":
            if data["card"] not in cards:
                add("unresolved-id", f"{n(data['card'])} is not a card.", data["decision"])
            for fact in data["facts"]:
                if fact not in facts:
                    add("unresolved-id", f"{n(fact)} is not a cited fact.", data["decision"])
            for ref in data["affects"]:
                if ITEM_ID.fullmatch(ref) and ref not in linked:
                    add("unresolved-id", f"{n(ref)} is not a linked item.", data["decision"])
        elif kind == "decision.superseded":
            if data["decision"] not in decisions:
                add("unresolved-id", f"{n(data['decision'])} is not a decision.", data["decision"])
            if data["by"] not in decisions:
                add("unresolved-id", f"{n(data['by'])} is not a decision.", data["decision"])
        elif kind == "assumption.recorded":
            if data["gap"] not in gaps:
                add("unresolved-id", f"{n(data['gap'])} is not a gap.", data["assumption"])
        elif kind == "assumption.closed":
            if data["assumption"] not in assumptions:
                add("unresolved-id", f"{n(data['assumption'])} is not an assumption.", data["assumption"])
            if FACT_ID.fullmatch(data["by"]) and data["by"] not in facts:
                add("unresolved-id", f"{n(data['by'])} is not a cited fact.", data["assumption"])
            if DEC_ID.fullmatch(data["by"]) and data["by"] not in decisions:
                add("unresolved-id", f"{n(data['by'])} is not a decision.", data["assumption"])
        elif kind == "item.linked":
            problem = origin_problem(data["origin"], data["refs"])
            if problem:
                add("origin-kind", f"{n(data['item'])}: {problem}.", data["item"])
            _refs_exist(add, data["origin"], data["refs"], data["item"], facts, decisions, assumptions, n)
            if must_on_assumption(data["origin"], data["text"]):
                add("must-on-assumption", f"MUST is not allowed on an asm item: {n(data['item'])}.", data["item"])
        elif kind == "item.updated":
            current = state["items"].get(data["item"]) or {}
            if data["item"] not in linked or "origin" not in current:
                add("unresolved-id", f"{n(data['item'])} is not a linked item.", data["item"])
            else:
                origin = current["origin"]
                problem = origin_problem(origin, data["refs"])
                if problem:
                    add("origin-kind", f"{n(data['item'])}: {problem}.", data["item"])
                else:
                    _refs_exist(add, origin, data["refs"], data["item"], facts, decisions, assumptions, n)
                if must_on_assumption(origin, data["text"]):
                    add("must-on-assumption", f"MUST is not allowed on an asm item: {n(data['item'])}.", data["item"])
        elif kind == "item.unlinked":
            if data["item"] not in linked:
                add("unresolved-id", f"{n(data['item'])} is not a linked item.", data["item"])
        elif kind in {"run.parked", "run.ended"}:
            for card in data["left"]:
                if card not in cards:
                    add("unresolved-id", f"{n(card)} is not a card.", event.get("run") or event["id"])
    created: dict[str, str] = {}
    for event in events:
        made = CREATES.get(event["type"])
        # Taking a claim again renews it, and a finding recorded again (struck or brought back, 2.0.0-alpha.33) or a
        # nomination recorded again (its cause or its fix, 2.0.0-alpha.37), or a suggestion recorded again (dismissed or
        # brought back, 2.0.0-alpha.38) is its latest state; none is a clash.
        if not made or event["type"] in ("claim.taken", "finding.recorded", "nomination.recorded",
                                         "suggestion.recorded"):
            continue
        item = event["data"][made[0]]
        first = created.setdefault(item, event["id"])
        if first != event["id"]:
            add("id-clash", f"Item id {item} is created by two events ({first} and {event['id']}).", item)
    for clash in state["disambiguated"]:
        add(
            "id-clash",
            f"Event id {clash['from']} is used by two different lines; the second one reads as {clash['to']}.",
            clash["from"],
        )
    for note_id, note in state["notes"].items():
        ids = [item["id"] for item in note.get("passage_list") or []]
        if len(ids) != len(set(ids)):
            add("unresolved-id", f"{n(note_id)} repeats a passage id.", note_id)
        known = set(ids)
        for block in note.get("know") or []:
            for cite in block.get("cites") or []:
                if cite not in known:
                    add("broken-pointer", f"{names.passage(note_id, cite)} is not in {n(note_id)}.", note_id)
    return findings


def _refs_exist(add, origin: str, refs: list[str], ident: str, facts, decisions, assumptions, n) -> None:
    for ref in refs:
        if origin == "src" and ref not in facts:
            add("unresolved-id", f"{n(ref)} is not a cited fact.", ident)
        elif origin == "dec" and ref not in decisions:
            add("unresolved-id", f"{n(ref)} is not a decision.", ident)
        elif origin == "asm" and ref not in assumptions:
            add("unresolved-id", f"{n(ref)} is not an assumption.", ident)


def _pointer(add, notes: dict, data: dict, repo: Path | None, names) -> None:
    fact = names.short(data["fact"])
    note = notes.get(data["note"])
    if note is None:
        add("broken-pointer", f"{fact} cites a missing note {names.short(data['note'])}.", data["fact"])
        return
    passages = note.get("passage_list")
    passage_shown = names.passage(data["note"], data["passage"])
    if passages is None:
        source = note.get("from_sources")
        if source and repo is not None and not (repo / source).exists():
            add("broken-pointer", f"{fact} points at a missing source.", data["fact"])
        else:
            add("broken-pointer", f"{fact} has no passage text to resolve {passage_shown}.", data["fact"])
        return
    match = next((item for item in passages if item["id"] == data["passage"]), None)
    if match is None:
        add("broken-pointer", f"{fact} passage {passage_shown} is not in the note.", data["fact"])
        return
    path = match.get("path")
    if not path or repo is None:
        return
    if match.get("repo"):
        _repo_pointer(add, fact, data, repo, match)
        return
    file_path = _inside(repo, path)
    if file_path is None or not file_path.is_file():
        add("broken-pointer", f"{fact} passage file is missing.", data["fact"])
        return
    try:
        body = file_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        add("broken-pointer", f"{fact} passage file is not UTF-8 text.", data["fact"])
        return
    if data["quote"] not in body:
        add("broken-pointer", f"{fact} quote is not in the source.", data["fact"])


def _repo_pointer(add, fact: str, data: dict, project: Path, match: dict) -> None:
    """A passage cited in a recorded repo (2.0.0-alpha.19): read at its commit there, else in its checkout. A
    repo the record does not hold, or a checkout that is not here, is not checked (another machine's clone)."""
    import subprocess  # noqa: PLC0415

    from crav1_2.repos import for_views  # noqa: PLC0415

    entry = next((item for item in for_views(project) or [] if item["repo"] == match["repo"]), None)
    if entry is None:
        return
    base = (project / entry["location"]) if not Path(entry["location"]).is_absolute() else Path(entry["location"])
    if not base.is_dir():
        return
    if match.get("commit"):
        from crav1_2.run_rules import git_env  # noqa: PLC0415  MSYS_NO_PATHCONV=1 on Git Bash (C005)

        shown = f"{match['commit']}:{match['path']}"
        done = subprocess.run(["git", "-C", str(base), "show", shown], capture_output=True, check=False,
                              env=git_env([shown]))
        if done.returncode != 0:
            add("broken-pointer", f"{fact} passage file is missing at its commit.", data["fact"])
            return
        body = done.stdout.decode("utf-8", errors="replace")
    else:
        file_path = base / match["path"]
        if not file_path.is_file():
            add("broken-pointer", f"{fact} passage file is missing.", data["fact"])
            return
        body = file_path.read_text(encoding="utf-8", errors="replace")
    if data["quote"] not in body:
        add("broken-pointer", f"{fact} quote is not in the source.", data["fact"])


def _inside(repo: Path, rel: str) -> Path | None:
    if not isinstance(rel, str) or rel.startswith("/") or "\\" in rel or ".." in rel.split("/"):
        return None
    root = repo.resolve()
    path = (root / rel).resolve()
    if path != root and root not in path.parents:
        return None
    return path


def lint_repo(repo: Path) -> list[dict]:
    from crav1_2.repo import read_events, require_init
    from crav1_2.scenarios import lint_repo_specs

    from crav1_2.paths import folder_problems

    require_init(repo)
    events = read_events(repo)
    return (lint_events(events, repo) + lint_repo_specs(repo) + lint_repo_plans(repo, events)
            + folder_problems(repo))


def lint_repo_plans(repo: Path, events: list[dict]) -> list[dict]:
    """The prod lint of each spec's plan (C071, ``crav1_2.plan_checks``): a production check that writes, and a
    production write with no owner or Risks line."""
    from crav1_2 import view_model as vm
    from crav1_2.plan_checks import slice_lint

    state = fold_events(events)
    out = []
    for slug in sorted(vm.slices_by_slug(state)):
        for line in slice_lint(repo, state, slug):
            out.append({"code": "prod-write" if line.startswith("Prod write:") else "prod-verify", "message": line,
                        "spec": slug})
    return out
