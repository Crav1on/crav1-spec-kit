"""``move-from-1x`` (2.0.0-alpha.43, C037; FD3 conflict 8; its own name again since 2.0.0-alpha.47): move a 1.x
repo to kit 2.0 in one preview, one yes and one commit.

The engine word stays ``import-1x [with-designs] [yes]``; the misc skill runs it as ``move-from-1x``. Without
``yes`` it shows what it would write and changes nothing. With ``yes`` it brings in, from the 1.x paths that
``crav1_2.names`` spells as import-only constants (there is no runtime path map; everything is written to its
``crav1/`` place directly):

- the 1.x record files (build progress, walk progress, claims) and authored ``tasks.md``, from the content root's
  specs and from the 1.x specs folder, as events (``crav1_2.import_1x``); a 1.x task with no ``(after:)`` waited
  on the task before it, and that wait is written as an explicit ``after_tasks``;
- each 1.x spec's ``spec.md``, ``plan.md`` and its ``adr/``, ``manual/`` and ``ui/`` files into
  ``crav1/specs/<slug>/``, and from its text: the kept-open questions (``question.opened``) with their ``Blocks:``
  lines as ``question.held`` (scope full: 2.0 holds a spec or a step), the ``## Approval needed`` items
  (``approval.requested``, and ``approval.recorded`` for an ``Approved:`` line), the ``verify.md`` rows
  (``verify.recorded``), the ``Synced at`` lines (``scan.done``) and the pull request notes on task rows
  (``branch.created`` and ``pr.opened``);
- notes, sources and research as notes in ``crav1/sot/<YYYY-MM-DD-slug>/``: a ``note.md`` and flat
  secret-redacted text copies, never a binary;
- the system notes into ``crav1/sot/system/`` (pages 2.0 builds from the log are left to it), and the environment
  marks and promotion lines as ``env.marked`` and ``promotion.lined`` events where a line names what 2.0 needs,
  with both files kept as a note;
- design topics, only with ``with-designs``: ``design.opened`` and the ``.md`` files as exports;
- ``.crav1/kit.json``, ``flags.local.json`` and ``chain.json`` merged into ``settings.json`` and
  ``settings.local.json``, and then cleared (the 1.x ``kit2`` flag is left out: only 1.x reads it, C147);
- the Markdown todos, converted into the JSONL files (``todos.convert``).

Every event is appended through the engine, so it carries the importing user (git ``user.name``) as ``for``. The
1.x files are removed once their content is in 2.0, so no 1.x file that 2.0 reads is left. The import commit is
followed by the kit's record commit, which holds only the log line naming it (``commit.created``): a commit cannot
name its own hash, so the record cannot be inside it.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from crav1_2 import names
from crav1_2 import slice_parse as sp
from crav1_2 import slice_read as sr
from crav1_2.errors import EngineError
from crav1_2.import_1x import _Writer, _branch, _run, _slug_of, slice_for
from crav1_2.paths import (
    PROJECT_DIR, SETTINGS, SETTINGS_LOCAL, SPECS_DIR, design_file_problem, guarded_move_retire,
    guarded_move_write, guarded_remove, guarded_write, note_rel, spec_rel, system_rel,
)

WITH_DESIGNS = "with-designs"
COMMIT_MESSAGE = "Move the repo from kit 1.x to kit 2.0"
SPEC_PARTS = ("adr", "manual", "ui")
# What the move turns into events and does not copy: the records, the task list and the 1.x views.
SPEC_EVENTS = ("tasks.md", "verify.md", "status.md", "walk-progress.md", "claims.md")
# Pages 2.0 builds from the log or the repo record; the 1.x copy is left to that page.
SYSTEM_BUILT = ("repos.md", "security.md", "sweep-progress.md", "landscape.md")
_SYNCED = re.compile(r"^\s*(?:-\s+)?Synced at:\s*(\S+)\s+(\S+)@([0-9a-f]{7,40}),\s*\d{4}-\d{2}-\d{2}", re.M)
_DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})-?(.*)$")
_FIELDS = re.compile(r"\s*\|\s*")
_PROD = re.compile(r"\b(?:prod|production|live)\b", re.I)
_PIPELINE = re.compile(r"^pipeline\s+(\S+?\.ya?ml)\b", re.I)
_SEE_ALSO = re.compile(r"^[ \t]*(?:[-*][ \t]+)?See also:\s*(.*?)\s*$")
_REF_TOKEN = re.compile(r"[A-Za-z0-9_-]+")
_LEFT_BINARY = "not UTF-8 text; no binary goes into the 2.0 folders"


def _line_of(text: str, needle: str) -> int:
    """The 1-based line of the first line that holds needle, else 1."""
    return next((n for n, line in enumerate(text.splitlines(), 1) if needle in line), 1)


def _text(path: Path) -> str | None:
    """A file's text, or None for a binary or non-UTF-8 file (never carried into git)."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeError:
        return None


def _redacted(text: str) -> str:
    from crav1_2.redact import redact_text  # noqa: PLC0415

    return redact_text(text)[0]


def _slug(text: str) -> str:
    out = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return out[:60].strip("-") or "note"


def _flat(rel: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", rel.replace("/", "-")).lstrip("-._")
    return (name or "file")[:120]


def _title(text: str, fallback: str) -> str:
    match = re.search(r"^#\s+(.+?)\s*$", text or "", re.M)
    return (match.group(1).strip() if match else fallback.replace("-", " ").capitalize())[:200]


def _files(path: Path) -> list[Path]:
    return [path] if path.is_file() else sorted(item for item in path.rglob("*") if item.is_file())


class Plan:
    """Everything the move would do, gathered before anything is written."""

    def __init__(self, repo: Path, with_designs: bool):
        self.repo = repo
        self.with_designs = with_designs
        self.today = date.today().isoformat()
        self.moves: list[tuple[str, str]] = []       # (1.x path, 2.0 path), written as 1.x text, redacted
        self.notes: list[dict] = []                  # note id, title, date, copies [(1.x path, copy name)]
        self.removes: list[str] = []                 # 1.x paths removed once carried over
        self.left: list[tuple[str, str]] = []        # (1.x path, why it stays)
        self.lines: list[str] = []                   # what the settings and todos do
        self.settings: dict = {}
        self.local: dict = {}
        self.designs: list[tuple[str, str]] = []     # (topic slug, title)
        self.specs: list[str] = []                   # 1.x spec slugs under the 1.x specs folder
        self.used_notes: set[str] = set()
        self.lossy: list[str] = []                   # what the move does not keep, with file and line (alpha.48)
        self.lossy_events: list[str] = []            # the same, found while the events are worked out
        self.clashes: list[str] = []                 # slugs in both spec folders (2.0.0-alpha.48: listed, not raised)

    def note(self, name: str, title: str, sources: list[tuple[str, str]], text: str = "") -> None:
        match = _DATED.match(name)
        when, rest = (match.group(1), match.group(2)) if match else (self.today, name)
        base = f"{when}-{_slug(rest or title)}"
        note_id, n = base, 2
        while note_id in self.used_notes:
            note_id, n = f"{base}-{n}", n + 1
        self.used_notes.add(note_id)
        self.notes.append({"note": note_id, "title": _title(text, title), "date": when, "copies": sources})


def _gather(repo: Path, state: dict, with_designs: bool, parked: bool = False) -> Plan:
    plan = Plan(repo, with_designs)
    plan.parked = parked
    plan.used_notes |= set((state.get("notes") or {}))
    _gather_specs(repo, plan)
    for root in (names.LEGACY_1X_NOTES, names.LEGACY_1X_SOURCES, names.LEGACY_1X_RESEARCH):
        _gather_notes(repo, plan, root)
    _gather_system(repo, plan)
    _gather_environments(repo, plan)
    _gather_designs(repo, plan)
    _gather_settings(repo, plan)
    return plan


def _gather_specs(repo: Path, plan: Plan) -> None:
    base = repo / names.LEGACY_1X_SPECS
    if not base.is_dir():
        return
    clashes = []
    for folder in sorted(path for path in base.iterdir() if path.is_dir()):
        if folder.name.startswith("_"):
            plan.left.append((f"{names.LEGACY_1X_SPECS}/{folder.name}/", "the 1.x template; 2.0 does not read it"))
            continue
        slug = folder.name
        if (repo / spec_rel(slug)).exists():
            clashes.append(slug)
            continue
        plan.specs.append(slug)
        extras = []
        for path in _files(folder):
            inside = path.relative_to(folder).as_posix()
            rel = f"{names.LEGACY_1X_SPECS}/{slug}/{inside}"
            text = _text(path)
            if text is None:
                plan.left.append((rel, _LEFT_BINARY))
                continue
            if inside in ("spec.md", "plan.md") or inside.split("/")[0] in SPEC_PARTS:
                plan.moves.append((rel, spec_rel(slug, inside)))
            elif inside not in SPEC_EVENTS and not inside.startswith("build-progress/"):
                extras.append((rel, _flat(inside)))
            plan.removes.append(rel)
        if extras:
            plan.note(f"{slug}-1x-files", f"{slug} 1.x files", extras)
    plan.clashes = clashes


def _gather_notes(repo: Path, plan: Plan, root: str) -> None:
    base = repo / root
    if not base.is_dir():
        return
    for entry in sorted(base.iterdir()):
        if entry.name.startswith(("_", ".")):
            plan.left.append((f"{root}/{entry.name}", "a 1.x template or hidden file; 2.0 does not read it"))
            continue
        copies, first = [], ""
        for path in _files(entry):
            rel = path.relative_to(repo).as_posix()
            text = _text(path)
            if text is None:
                plan.left.append((rel, _LEFT_BINARY))
                continue
            copies.append((rel, _flat(path.relative_to(entry if entry.is_dir() else base).as_posix())))
            first = first or text
            plan.removes.append(rel)
        if copies:
            stem = entry.stem if entry.is_file() else entry.name
            plan.note(stem, stem, copies, first)


def _gather_system(repo: Path, plan: Plan) -> None:
    base = repo / names.LEGACY_1X_SYSTEM
    if not base.is_dir():
        return
    for path in _files(base):
        inside = path.relative_to(base).as_posix()
        rel = f"{names.LEGACY_1X_SYSTEM}/{inside}"
        if inside.startswith("_"):
            plan.left.append((rel, "the 1.x template; 2.0 does not read it"))
            continue
        text = _text(path)
        if text is None:
            plan.left.append((rel, _LEFT_BINARY))
            continue
        if inside in SYSTEM_BUILT:
            plan.lines.append(f"- `{rel}`: 2.0 builds this page from the log and the repo record, so it is not "
                              "copied.")
        elif (repo / system_rel(inside)).exists():
            plan.left.append((rel, f"`{system_rel(inside)}` already exists"))
            continue
        else:
            plan.moves.append((rel, system_rel(inside)))
        plan.removes.append(rel)


def _gather_environments(repo: Path, plan: Plan) -> None:
    base = repo / names.LEGACY_1X_ENVIRONMENTS
    if not base.is_dir():
        return
    copies = []
    for path in _files(base):
        rel = path.relative_to(repo).as_posix()
        if _text(path) is None:
            plan.left.append((rel, _LEFT_BINARY))
            continue
        copies.append((rel, _flat(path.relative_to(base).as_posix())))
        plan.removes.append(rel)
    if copies:
        plan.note("1x-environments", "1.x environment marks and promotion lines", copies)


def _gather_designs(repo: Path, plan: Plan) -> None:
    base = repo / names.LEGACY_1X_DESIGNS
    if not base.is_dir():
        return
    if not plan.with_designs:
        plan.left.append((f"{names.LEGACY_1X_DESIGNS}/", f"design topics come only on request: add {WITH_DESIGNS}"))
        return
    for folder in sorted(path for path in base.iterdir() if path.is_dir()):
        topic = _slug(folder.name)
        title = folder.name
        for path in _files(folder):
            rel = path.relative_to(repo).as_posix()
            dest = f"{names.DESIGN_DIR}/{topic}/exports/{_flat(path.relative_to(folder).as_posix())}"
            text = _text(path)
            if text is None or design_file_problem(dest):
                plan.left.append((rel, "a design export keeps only .md text in git"))
                continue
            title = _title(text, title) if path.name in ("README.md", "design.md", "index.md") else title
            plan.moves.append((rel, dest))
            plan.removes.append(rel)
        plan.designs.append((topic, title))


def _json(repo: Path, rel: str) -> dict | None:
    path = repo / rel
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise EngineError(f"Refused: {rel} is not readable JSON; fix or remove it and run the move again. Nothing "
                          "changed.") from exc
    if not isinstance(data, dict):
        raise EngineError(f"Refused: {rel} is not a JSON object; nothing changed.")
    return data


def _gather_settings(repo: Path, plan: Plan) -> None:
    from crav1_2 import settings  # noqa: PLC0415

    # The swap-over reads the parked 1.x folder (2.0.0-alpha.48); a move on its own reads .crav1/.
    kit_rel, flags_rel, chain_rel = names.PARKED_MOVE_FILES if getattr(plan, "parked", False) else names.MOVE_FILES
    kit = _json(repo, kit_rel)
    flags = _json(repo, flags_rel)
    chain = _json(repo, chain_rel)
    if kit is not None:
        vendors = [item for item in kit.get("vendors") or [] if isinstance(item, str)]
        if vendors:
            line = _line_of((repo / kit_rel).read_text(encoding="utf-8"), '"vendors"')
            plan.lossy.append(f"- `{kit_rel}:{line}`: the vendors {', '.join(vendors)} are dropped; kit 2.0 installs "
                              "its vendors once for you at user level, not per repo.")
        plan.lines.append(f"- `{kit_rel}` lists the vendors {', '.join(vendors) or 'none'}. Kit 2.0 "
                          "installs its vendors once for you at user level, not per repo, so nothing is kept from "
                          "it; the file is cleared.")
        plan.removes.append(kit_rel)
    if flags is not None:
        on = sorted(name for name, value in flags.items() if value is True and name != names.LEGACY_1X_KIT2_FLAG
                    and settings._word(name))
        dropped = sorted(name for name in flags if name not in on)
        if on:
            current = settings.read_local(repo)
            plan.local = {**current, "flags": sorted(set(current.get("flags") or []) | set(on))}
        plan.lines.append(f"- `{flags_rel}`: " + (f"the flags {', '.join(on)} go into `{SETTINGS_LOCAL}`"
                                                              if on else "no flag to keep")
                          + (f"; {', '.join(dropped)} is left out (only 1.x reads it)" if dropped else "")
                          + ". The file is cleared.")
        plan.removes.append(flags_rel)
    if chain is not None:
        method = chain.get("method") or chain.get("merge_method")
        plan.settings = {**settings.read(repo), "chain": {"method": "merge"}}
        if method not in (None, "merge"):
            line = _line_of((repo / chain_rel).read_text(encoding="utf-8"), str(method))
            plan.lossy.append(f"- `{chain_rel}:{line}`: it said {method}; kit 2.0 merges with a merge commit, so the "
                              f"{method} setting is dropped.")
        plan.lines.append(f"- `{chain_rel}` goes into `{SETTINGS}` as the chain, which merges with a "
                          "merge commit" + (f" (it said {method}; kit 2.0 never squashes)" if method not in
                                            (None, "merge") else "") + ". The file is cleared.")
        plan.removes.append(chain_rel)


def _moved_text(src: str, dst: str, text: str) -> str:
    """The 1.x text as it lands. A moved spec.md gains the 2.0 status line, so the 2.0 words take it as a 2.0 spec."""
    from crav1_2.spec_views import STATUS_LINK  # noqa: PLC0415

    if dst.endswith("/spec.md") and src.startswith(names.LEGACY_1X_SPECS + "/") \
            and STATUS_LINK not in text.replace("\r\n", "\n").split("\n"):
        text = text.rstrip("\n") + "\n\n" + STATUS_LINK + "\n"
    return text


# Events from a 1.x spec's text ------------------------------------------------------------------------------------


def _question_block(lines: list[str], question) -> range:
    """The line indexes (0-based) of the indented lines under one top-level question bullet."""
    end = question.line
    while end < len(lines) and not lines[end].startswith(("- ", "#")) and (
            not lines[end].strip() or lines[end][:1] in (" ", "\t")):
        end += 1
    return range(question.line, end)


def _see_also(lines: list[str], block: range) -> tuple[list[str], list[int]]:
    """(item refs, 1-based lines) of the See also lines in one question block (2.0.0-alpha.48)."""
    from crav1_2 import ids  # noqa: PLC0415

    refs, where = [], []
    for index in block:
        match = _SEE_ALSO.match(lines[index])
        if match:
            where.append(index + 1)
            refs += [token for token in _REF_TOKEN.findall(sp.strip_comments(match.group(1)))
                     if ids.is_ref(token) and token not in refs]
    return refs, where


def _answer_text(question) -> str:
    marks = [mark.split(":", 1)[1].strip() for mark in question.marks if mark.lower().startswith("answered:")]
    text = " ".join(" ".join(mark.split()) for mark in marks if mark)
    return (text or "Answered in 1.x.")[:8000]


def _spec_events(repo: Path, base: str, slug: str, run: dict, writer: _Writer, notes: list[str],
                 seen: dict) -> None:
    state = run["state"] if run.get("state") is not None else seen["state"]
    folder = repo / base / slug
    spec = _text(folder / "spec.md") or ""
    tasks_text = _text(folder / "tasks.md") or ""
    verify_text = _text(folder / "verify.md") or ""
    if not (spec or tasks_text or verify_text):
        return
    slice_of = run.get("slice_of") or {}
    slice_id = slice_of.get(slug) or slice_for(repo, state, slug, writer, base)
    task_of = run.get("task_of") or {}
    known_questions = {rec.get("text"): rec for rec in (state.get("questions") or {}).values()
                       if rec.get("slice") == slice_id}
    spec_file = f"{base}/{slug}/spec.md"
    lines = spec.splitlines()
    attached: set[int] = set()
    for question in sp.questions(spec):
        text = question.text.strip()
        if not text:
            continue
        rec = known_questions.get(text)
        block = _question_block(lines, question)
        refs, where = _see_also(lines, block)
        if question.answered:
            # 2.0.0-alpha.48 (3.16): an answered 1.x question becomes question.opened, then question.answered with
            # the Answered text; a See also line under it gives the answer's refs.
            attached |= set(where) if refs else set()
            if (rec and rec.get("status") == "answered") or (slice_id, text) in seen["answered"]:
                continue
            qid = rec["question"] if rec else seen["questions"].get((slice_id, text))
            if qid is None:
                qid = writer.add("question.opened", {"slice": slice_id, "text": text}, f'question "{text}"')
                seen["questions"][(slice_id, text)] = qid
            seen["answered"].add((slice_id, text))
            body = {"question": qid, "answer": _answer_text(question), **({"refs": refs} if refs else {})}
            writer.add("question.answered", body, f'"{text}" answered (1.x Answered line'
                       + (f", see also {', '.join(refs)})" if refs else ")"))
            continue
        qid = rec["question"] if rec else seen["questions"].get((slice_id, text))
        if qid is None:
            qid = writer.add("question.opened", {"slice": slice_id, "text": text}, f'question "{text}"')
            seen["questions"][(slice_id, text)] = qid
        held = bool(rec and rec.get("holds"))
        if question.kind in ("tasks", "whole", "unparsed") and not held:
            writer.add("question.held", {"question": qid, "scope": "full"},
                       f'"{text}" holds the spec (Blocks: {question.blocks or "whole slice"})')
            if question.kind == "tasks":
                notes.append(f'"{text}" blocked {", ".join(question.tasks)} in 1.x; 2.0 holds a whole spec or one '
                             "step, so it holds the whole spec. Hold one step instead with `hold-tasks`.")
                seen["lossy"].append(f"- `{spec_file}:{question.line}`: Blocks {', '.join(question.tasks)} becomes a "
                                     "whole-spec hold; 2.0 holds a whole spec or one step.")
    if base == names.LEGACY_1X_SPECS:
        for number, line in enumerate(lines, 1):
            if number not in attached and _SEE_ALSO.match(line):
                seen["lossy"].append(f"- `{spec_file}:{number}`: a See also line with no answered question to carry "
                                     "it; it stays in the moved spec text only.")
    _approvals(spec, slice_id, task_of, slug, state, writer)
    for number, status in sorted(sr.verify_statuses(verify_text).items()):
        task = task_of.get((slug, number))
        if not task or (state.get("tasks") or {}).get(task, {}).get("verify") or f"{number}@{slug}" in seen["verify"]:
            continue
        result = "verified" if sr.verify_passed(status) else "failed" if "fail" in status.lower() else None
        if result:
            seen["verify"].add(f"{number}@{slug}")
            writer.add("verify.recorded", {"task": task, "result": result, "how": f"1.x verify row: {status.strip()}"},
                       f"{number} {result} (1.x verify row)")
    covered = {(rec.get("repo"), commit) for rec in (state.get("scans") or {}).values()
               for commit in rec.get("covered") or []} if isinstance(state.get("scans"), dict) else set()
    for repo_name, branch, commit, in _SYNCED.findall(spec):
        if (repo_name, commit) in covered or (repo_name, commit) in seen["synced"]:
            continue
        seen["synced"].add((repo_name, commit))
        writer.add("scan.done", {"repo": repo_name, "covered": [commit], "imported": 0},
                   f"{repo_name} read up to {branch}@{commit[:7]} (Synced at)")
    branch_of = run.get("branch_of") or seen["branches"]
    prs = {rec.get("number") for rec in (state.get("prs") or {}).values()} | seen["prs"]
    for row in sr.parse_tasks(tasks_text):
        for number in row["pr_notes"]:
            if number in prs:
                continue
            if not row["branch"]:
                notes.append(f"T{row['id']} of {slug} names pull request {number} with no branch; it stays in the "
                             "task's text only.")
                continue
            task = task_of.get((slug, f"T{row['id']}"))
            branch = _branch(row["branch"], "main", slug, [task] if task else [], state, {slug: slice_id},
                             branch_of, writer)
            writer.add("pr.opened", {"number": number, "branch": branch, "into": "main"},
                       f"pull request {number} from {row['branch']} (PR note on T{row['id']})")
            prs.add(number)
            seen["prs"].add(number)


def _approvals(spec: str, slice_id: str, task_of: dict, slug: str, state: dict, writer: _Writer) -> None:
    known = {(rec.get("slice"), rec.get("role")) for rec in (state.get("approvals") or {}).values()}
    current = None
    items = []
    for line in sr.section(spec, "## Approval needed"):
        if line.startswith("- ") and not line.startswith("  "):
            current = {"text": line[2:].strip(), "marks": []}
            items.append(current)
        elif current is not None and line.startswith("  - "):
            current["marks"].append(line[4:].strip())
    for item in items:
        person, holds, approved = None, [], None
        for mark in item["marks"]:
            low = mark.lower()
            if low.startswith("person:"):
                person = mark.split(":", 1)[1].strip()
            elif low.startswith("holds:"):
                holds += re.findall(r"T\d+", mark)
            elif mark.startswith("Approved:"):
                approved = sr._parse_approved(mark) or approved
        role = (person or item["text"])[:120]
        if not role or (slice_id, role) in known:
            continue
        known.add((slice_id, role))
        task_ids = [task_of[(slug, handle)] for handle in holds if (slug, handle) in task_of]
        approval = writer.add("approval.requested", {"role": role, "holds": task_ids, "slice": slice_id},
                              f"approval by {role}" + (f" holds {', '.join(holds)}" if holds else ""))
        if approved:
            writer.add("approval.recorded", {"approval": approval, "role": role, "who": approved},
                       f"{approved} approved ({role})")


def _environment_events(repo: Path, writer: _Writer, notes: list[str], state: dict,
                        lossy: list[str] | None = None) -> None:
    from crav1_2.event_types import ENV_HOSTS, ENV_KINDS  # noqa: PLC0415

    seen_envs = {(rec.get("env"), rec.get("host")) for rec in (state.get("envs") or {}).values()}
    marks = _text(repo / names.LEGACY_1X_MARKS) or ""
    for number, line in enumerate(marks.splitlines(), 1):
        fields = [field.strip("` ") for field in _FIELDS.split(line.strip().strip("-").strip()) if field.strip()]
        if len(fields) < 3 or line.lstrip().startswith(("#", "|")):
            continue
        host = next((field for field in fields if field in ENV_HOSTS), None)
        kind = next((field for field in fields if field in ENV_KINDS), None)
        name = next((field for field in fields if field not in (host, kind)), None)
        if not (host and kind and name):
            notes.append(f"marks.md line {number} names no host or kind 2.0 knows; it stays in the environments note. "
                         "Read the environments again with `read-environment`.")
            continue
        if (name, host) in seen_envs:
            continue
        seen_envs.add((name, host))
        writer.add("env.marked", {"env": name, "host": host, "kind": kind,
                                  "production": bool(_PROD.search(" ".join(fields))),
                                  "source": f"1.x marks.md line {number}"}, f"environment {name} on {host}")
    promotion = _text(repo / names.LEGACY_1X_PROMOTION) or ""
    order = 0
    for number, line in enumerate(promotion.splitlines(), 1):
        fields = [field.strip("` ") for field in _FIELDS.split(line.strip().strip("-").strip())]
        if len(fields) != 4 or line.lstrip().startswith(("#", "|")):
            continue
        repo_name, branch, env, where = fields
        match = _PIPELINE.match(where)
        if not match:
            notes.append(f"promotion.md line {number} names a pipeline, not its YAML file; it stays in the "
                         "environments note. Map it again with `map-cicd`.")
            continue
        order += 1
        if "(after " in env and lossy is not None:
            lossy.append(f"- `{names.LEGACY_1X_PROMOTION}:{number}`: `{env}` names an order; 2.0 ranks promotion "
                         f"lines by their order in the file, so the `({env.split(' (', 1)[1]}` part is dropped.")
        writer.add("promotion.lined", {"pipeline": match.group(1), "repo": repo_name, "env": env.split(" (")[0],
                                       "branch": branch, "order": order, "source": f"1.x promotion.md line {number}"},
                   f"{branch} goes to {env.split(' (')[0]} through {match.group(1)}")


def _note_events(plan: Plan, writer: _Writer) -> list[tuple[str, bytes]]:
    """One note.added per note, and the files it writes: note.md and the flat redacted copies."""
    from crav1_2.notes import render_note  # noqa: PLC0415
    from crav1_2.repo import git_user  # noqa: PLC0415

    who = git_user(plan.repo) or "engine"
    out = []
    for note in plan.notes:
        files = ["note.md"] + [name for _rel, name in note["copies"]]
        body = {"note": note["note"], "kinds": ["document"], "date": note["date"], "files": files,
                "from_sources": None, "passages": 0, "title": note["title"], "added_by": who}
        writer.add("note.added", body, f"note {note['note']} ({len(note['copies'])} copied file"
                   f"{'s' if len(note['copies']) != 1 else ''})")
        out.append((note_rel(note["note"]), render_note(body).encode("utf-8")))
        for rel, name in note["copies"]:
            out.append((note_rel(note["note"], name), _redacted(_text(plan.repo / rel) or "").encode("utf-8")))
    return out


def _events(repo: Path, plan: Plan, writer: _Writer, state: dict) -> dict:
    notes: list[str] = []
    runs = []
    plan.lossy_events = []  # worked out again on each pass (the dry pass, then the write)
    seen = {"questions": writer.questions, "verify": set(), "synced": set(), "prs": set(), "state": state,
            "answered": set(), "lossy": plan.lossy_events,
            "branches": {rec.get("name"): rec["branch"] for rec in (state.get("branches") or {}).values()}}
    for base in (SPECS_DIR, names.LEGACY_1X_SPECS):
        run = _run(repo, writer.write, base, writer, state)
        run["base"] = base
        runs.append(run)
        notes += run["notes"]
        slugs = sorted({_slug_of(rel, base)[0] for rel in run["files"] + run["authored"]})
        if base == names.LEGACY_1X_SPECS:
            slugs = sorted(set(slugs) | set(plan.specs))
        for slug in slugs:
            _spec_events(repo, base, slug, run, writer, notes, seen)
    _environment_events(repo, writer, notes, state, plan.lossy_events)
    known_topics = {rec.get("topic") for rec in (state.get("designs") or {}).values()}
    for topic, title in plan.designs:
        if topic not in known_topics:
            writer.add("design.opened", {"topic": topic}, f"design topic {topic} ({title})")
    files = _note_events(plan, writer)
    return {"runs": runs, "notes": notes, "files": files}


# The all-targets pre-check (2.0.0-alpha.48, 2.10, 3.18) ----------------------------------------------------------


def _nearest(path: Path) -> Path:
    while not path.exists() and path.parent != path:
        path = path.parent
    return path


def target_problems(repo: Path, plan: Plan, files: list[tuple[str, bytes]]) -> list[str]:
    """Every reason the move could not write all its targets, worked out before anything is written: a target that
    already exists (design exports and note files included), a parent that is not a writable folder, and a slug in
    both spec folders. Empty when every target is free."""
    import os  # noqa: PLC0415

    out = [f"both the 1.x specs folder and the 2.0 specs hold {slug}: keep one ({names.LEGACY_1X_SPECS}/{slug}/ or "
           f"{SPECS_DIR}/{slug}/)" for slug in plan.clashes]
    seen = set()
    for rel in [dst for _src, dst in plan.moves] + [rel for rel, _data in files]:
        if rel in seen:
            out.append(f"`{rel}` is written twice by the move")
            continue
        seen.add(rel)
        path = repo / rel
        if path.exists() or path.is_symlink():
            out.append(f"`{rel}` already exists; the move never writes over a file")
            continue
        parent = _nearest(path.parent)
        if not parent.is_dir() or not os.access(parent, os.W_OK | os.X_OK):
            shown = parent.relative_to(repo).as_posix() if parent.is_relative_to(repo) else parent.name
            out.append(f"`{rel}`: `{shown or '.'}` is not a writable folder")
    return out


# The word ---------------------------------------------------------------------------------------------------------


def _todo_files(folder: str) -> tuple[str, str]:
    from crav1_2.paths import ONE_X_TODOS, PARKED_TODOS  # noqa: PLC0415

    return PARKED_TODOS if folder == names.LEGACY_1X_PARKED else ONE_X_TODOS


def _todos_present(repo: Path, folder: str = names.LEGACY_1X_DIR) -> bool:
    return any((repo / rel).is_file() for rel in _todo_files(folder))


def move_word(repo: Path, words: list[str], *, commit: bool = True, one_x_dir: str = names.LEGACY_1X_DIR) -> dict:
    """``import-1x [with-designs] [yes]``: the preview, or the move after the yes.

    ``commit=False`` (2.0.0-alpha.46) is the swap-over's: the move writes and removes as usual but makes no commit and
    no record commit, so the swap-over holds it in its own one commit. ``one_x_dir`` (2.0.0-alpha.48) is the
    swap-over's too: ``names.LEGACY_1X_PARKED`` reads the 1.x settings and todos from the parked folder."""
    if one_x_dir not in (names.LEGACY_1X_DIR, names.LEGACY_1X_PARKED):
        raise EngineError("Refused: the move reads only the 1.x folder or the swap-over's parked one.")
    from crav1_2 import todos  # noqa: PLC0415
    from crav1_2.generated import FAST_CHURN  # noqa: PLC0415
    from crav1_2.import_1x import _commit, _state  # noqa: PLC0415
    from crav1_2.repo import require_init  # noqa: PLC0415
    from crav1_2.view_run import log_tip, view_state, write_views  # noqa: PLC0415

    require_init(repo)
    options = [word for word in words if word != "yes"]
    if options not in ([], [WITH_DESIGNS]) or words.count("yes") > 1 or (words and "yes" in words[:-1]):
        raise EngineError(f"Refused: import-1x takes {WITH_DESIGNS}, then optional yes.")
    write = words[-1:] == ["yes"]
    state = _state(repo)
    plan = _gather(repo, state, WITH_DESIGNS in options, one_x_dir == names.LEGACY_1X_PARKED)
    todo_files = _todo_files(one_x_dir)
    # The plan runs as a dry pass first (2.0.0-alpha.48): every target is checked before any event or file is
    # written, and any problem refuses with the full list.
    writer = _Writer(repo, False)
    done = _events(repo, plan, writer, state)
    problems = target_problems(repo, plan, done["files"])
    if problems:
        raise EngineError("Refused: the move would not write every target, so nothing was written: "
                          + "; ".join(problems) + ". Move or remove them and run the move again.")
    if write:
        writer = _Writer(repo, True)
        done = _events(repo, plan, writer, state)
    runs = done["runs"]
    records = [rel for run in runs for rel in run["files"] if rel not in run["kept"]]
    kept = [rel for run in runs for rel in run["kept"]]
    authored = [rel for run in runs for rel in run["authored"]]
    todo_preview = todos.convert(repo, False, todo_files) if _todos_present(repo, one_x_dir) else None
    if not (writer.count or plan.moves or plan.removes or records or todo_preview or authored):
        return {"wrote": [], "events": 0, "text": "Nothing to import: no 1.x record files are left.\n"}
    removing = sorted(set(records + [rel for rel in authored if not rel.startswith(SPECS_DIR + "/")]
                          + plan.removes) - set(kept))
    if not write:
        yes = f"python -m crav1_2 import-1x {' '.join(options + ['yes'])}".replace("  ", " ")
        lines = [f"The move would write {writer.count} event{'s' if writer.count != 1 else ''} "
                 f"({writer.local} to the personal log), {len(plan.moves) + len(done['files'])} file"
                 f"{'s' if len(plan.moves) + len(done['files']) != 1 else ''} and remove {len(removing)} 1.x file"
                 f"{'s' if len(removing) != 1 else ''}:", *writer.lines]
        if plan.moves:
            lines += ["", "Files it carries over:", *[f"- `{src}` to `{dst}`" for src, dst in plan.moves]]
        if plan.notes:
            lines += ["", "Notes it writes:", *[f"- `{note_rel(note['note'])}` with {len(note['copies'])} copied "
                                                f"file{'s' if len(note['copies']) != 1 else ''}"
                                                for note in plan.notes]]
        if todo_preview:
            lines += ["", "Todos: " + todo_preview["text"].strip()]
        if plan.lines:
            lines += ["", "Settings and pages:", *plan.lines]
        lines += ["", "Files it removes:", *[f"- `{rel}`" for rel in removing]]
        binaries = [f"- `{rel}`: a binary or non-UTF-8 file; it is left out of the 2.0 folders."
                     for rel, why in plan.left if why == _LEFT_BINARY]
        if plan.lossy or plan.lossy_events or binaries:
            # 2.0.0-alpha.48 (3.3, 3.15, 3.18): every point the move loses, with the file and line it comes from.
            lines += ["", "What the move does not keep:", *plan.lossy, *plan.lossy_events, *binaries]
        if plan.left or kept:
            lines += ["", "Left as they are:", *[f"- `{rel}`: {why}" for rel, why in plan.left],
                      *[f"- `{rel}`: it could not be read" for rel in kept]]
        lines += [*done["notes"], "", "Move this repo from kit 1.x now?",
                  "1. Move it: write the events and files above, remove the 1.x files and commit in one commit, "
                  f"then record that commit (Recommended): `{yes}`",
                  "2. Keep the 1.x files for now: nothing changes"]
        return {"wrote": [], "events": writer.count, "moves": plan.moves, "removes": removing,
                "not_kept": plan.lossy + plan.lossy_events + binaries,
                "notes": [note["note"] for note in plan.notes], "text": "\n".join(lines) + "\n"}
    written = []
    for src, dst in plan.moves:
        guarded_move_write(repo, dst, _moved_text(src, dst, _redacted(_text(repo / src) or "")).encode("utf-8"))
        written.append(dst)
    for rel, data in done["files"]:
        guarded_write(repo, rel, data)
        written.append(rel)
    from crav1_2 import settings  # noqa: PLC0415

    if plan.settings:
        settings.write(repo, plan.settings)
        written.append(SETTINGS)
    if plan.local:
        settings.write_local(repo, plan.local)
        written.append(SETTINGS_LOCAL)
    converted = todos.convert(repo, True, todo_files) if todo_preview else None
    if converted:
        written += [rel for rel in converted["wrote"] if rel.startswith(PROJECT_DIR + "/")]
    for rel in removing:
        if rel.startswith(SPECS_DIR + "/"):
            guarded_remove(repo, rel)
        else:
            guarded_move_retire(repo, rel)
    views = write_views(repo, view_state(repo), upto=log_tip(repo),
                        replace_1x={rel for rel in authored if rel.startswith(SPECS_DIR + "/")})
    from crav1_2.paths import ONE_X_TODOS, TODOS_TEAM  # noqa: PLC0415

    paths = [f"{PROJECT_DIR}/events.jsonl", f"{PROJECT_DIR}/.gitignore", f"{PROJECT_DIR}/.gitattributes",
             f"{PROJECT_DIR}/engine.json", TODOS_TEAM, *ONE_X_TODOS, *written, *removing,
             *[rel for rel in views["wrote"] if rel not in FAST_CHURN]]
    if not commit:
        return {"wrote": sorted(set(written + views["wrote"])), "removed": removing, "events": writer.count,
                "commit": None, "text": f"Moved the repo from kit 1.x: {writer.count} event"
                f"{'s' if writer.count != 1 else ''}, {len(written)} file{'s' if len(written) != 1 else ''} written "
                f"and {len(removing)} 1.x file{'s' if len(removing) != 1 else ''} removed; not committed.\n"}
    commit = _commit(repo, sorted(set(paths)), COMMIT_MESSAGE)
    lines = [f"Moved the repo from kit 1.x: {writer.count} event{'s' if writer.count != 1 else ''} "
             f"({writer.local} to the personal log), {len(written)} file{'s' if len(written) != 1 else ''} written "
             f"and {len(removing)} 1.x file{'s' if len(removing) != 1 else ''} removed.", *done["notes"]]
    if converted:
        lines.append(converted["text"].strip())
    lines.append(f"Committed it in one commit ({commit}), then recorded it as kit work in a record commit that holds "
                 "only the log line (commit.created): a commit cannot name its own hash." if commit else
                 "Not a git work tree, so nothing was committed.")
    return {"wrote": sorted(set(written + views["wrote"])), "removed": removing, "events": writer.count,
            "commit": commit, "text": "\n".join(lines) + "\n"}
