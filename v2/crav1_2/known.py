"""``known``: one shared read of what is known (2.0.0-alpha.41, C135, decision 54). ``read`` writes nothing.

``known read [<question or target>] [repo <name>]`` reads, in one pass with a size cap, every area the kit holds:

- ``sot``: the Source of Truth notes (titles, passages, know blocks), facts, decisions and assumptions;
- ``specs``: each spec folder's ``spec.md`` and ``plan.md``;
- ``system``: the system notes, ``security.md`` included, but not the glossary;
- ``glossary``: the glossary page of the system notes, when there is one;
- ``code``: ``git grep`` in the kit's own repo (outside the content root and the project folder), or in a code
  repo beside it through ``repo <name>`` from the client repo record;
- ``log``: the folded event log: questions and their holds, tasks, review findings, nominations and pull request
  threads;
- ``live``: the saved environments page (``generated.ENV_VIEW``), each row with the date it was last read.

The answer packet holds the hits per area, and every hit names its source: a file and line, or the handle (the
id) of the event-log item.
A question is cut into its significant words; a target (one word, such as a slug or a topic) is matched whole and
with its hyphens as spaces. Nothing is written: no event, no view, no file.

A lens (``lens known-about`` or ``lens where-we-stand``) is a starting area, not a wall (decision 54): with fewer
than ``THIN`` hits there the answer widens across the other areas and says where each part came from. With no
question, no target and no focus option, the words card is the answer. ``focus-security`` and ``focus-pending``
put their items first; ``only-mine`` keeps the items the log says were written for the caller (``repo.by_user``).

``read-live-now`` (A10 D6) is the one consent to a live read: it runs ``env read`` first, with the production guard
on every name, and only then cites the environments page with its dates. Without ``yes`` the read previews and
writes nothing; with ``yes`` it writes what ``env read yes`` writes (the new marks and the page), and nothing else.

The explain lenses (C139 to C141): ``explain-system`` reads the system notes and glossary first (with no question,
their outline, and the specs they do not mention); ``explain-tech`` reads code and the specs first; ``explain-code``
walks a file (the entry point, then each top-level step), a function (its definition, then its callers) or a diff
(each hunk) in run order. They write nothing. ``known keep-note <technology> [in <slug>] [yes]`` is the one writer:
after a yes, one note under the AI notes folder (``names.AI_NOTES_DIR``) marked ai-summary, and with ``in`` one
``note.marked`` (used_by ``spec <slug>``) that links it to the spec (A10 D10).
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from crav1_2 import names as kit_names
from crav1_2.errors import EngineError
from crav1_2.paths import note_rel, spec_dir, system_rel

AREAS = ("sot", "specs", "system", "glossary", "code", "log", "live")
LABELS = {"sot": "SoT notes", "specs": "specs", "system": "system notes", "glossary": "the glossary",
          "code": "code", "log": "the event log", "live": "live reads"}
GLOSSARY = system_rel("glossary.md")
# The size cap of one pass: bytes read from one file, bytes read in all, hits kept per area, characters per line.
FILE_CAP = 256 * 1024
READ_CAP = 4 * 1024 * 1024
PER_AREA = 12
WALK_CAP = 40  # the steps of one explain-code walk
LINE_CAP = 200
GREP_TIMEOUT = 30
# A lens is a starting area, not a wall (decision 54): with fewer hits than THIN there, the answer widens.
THIN = 2
# Each lens word, its primary areas, and whether it needs a target.
LENSES = {"known-about": (("sot",), True), "where-we-stand": (("specs", "log"), True),
          # The explain words (C139 to C141): the system notes and glossary; where the project uses a technology;
          # a file, a function or a diff walked in run order.
          "explain-system": (("system", "glossary"), False), "explain-tech": (("code", "specs"), True),
          "explain-code": (("code",), True)}
FOCUS = ("focus-security", "focus-pending")
# read-live-now (A10 D6): the one consent to a live read; nothing is read live without it.
LIVE = "read-live-now"
OPTIONS = FOCUS + ("only-mine", LIVE)
USAGE = ("known read [<question or target>] [lens <word>] [focus-security|focus-pending] [only-mine] "
         "[read-live-now [yes]] [repo <name>] | known keep-note <technology> [in <slug>] [yes]")
LIVE_OFFER = ("Nothing was read live. `read-live-now` reads the environments first (names only; production stops "
              "at its name), then cites them with their date.")

_STOP = {
    "a", "an", "the", "and", "or", "of", "to", "for", "in", "on", "is", "are", "was", "were", "be", "who", "how",
    "what", "when", "where", "which", "does", "do", "did", "will", "with", "from", "that", "this", "into", "not",
    "can", "before", "after", "about", "than", "then", "them", "they", "their", "we", "our", "us", "know", "known",
    "there", "have", "has", "any", "all", "why", "much", "many", "some", "should", "would", "could", "it", "its",
}
_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9_]*")


class Reader:
    """The size cap of one pass: each file is read up to ``FILE_CAP``, and the pass stops at ``READ_CAP``."""

    def __init__(self) -> None:
        self.used = 0
        self.capped = False

    def take(self, size: int) -> bool:
        if self.used + size > READ_CAP:
            self.capped = True
            return False
        self.used += size
        return True

    def text(self, path: Path) -> str | None:
        try:
            with path.open("rb") as handle:
                data = handle.read(FILE_CAP + 1)
        except OSError:
            return None
        if len(data) > FILE_CAP:
            data = data[:FILE_CAP]
            self.capped = True
        if b"\x00" in data or not self.take(len(data)):
            return None
        return data.decode("utf-8", "replace")


# Terms and matching ---------------------------------------------------------------------------------------------


def terms_of(text: str) -> list[str]:
    """The words a hit must hold. One word (a slug, a topic, a file name) is matched whole and with its hyphens as
    spaces; a question by its significant words (four letters or more, or an acronym)."""
    text = " ".join(str(text or "").split())
    if not text:
        return []
    if " " not in text:
        whole = text.lower()
        spaced = whole.replace("-", " ").replace("_", " ")
        return [whole] + ([spaced] if spaced != whole else [])
    found: list[str] = []
    for word in _WORD.findall(text):
        low = word.lower()
        if low in _STOP or low in found:
            continue
        if len(low) >= 4 or (len(word) >= 2 and word.isupper()):
            found.append(low)
    return found


def score(text: str, terms: list[str]) -> int:
    """How many of the terms the text holds (0: no hit)."""
    hay = str(text or "").lower()
    return sum(1 for term in terms if term in hay)


def _clip(text: str) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= LINE_CAP else text[: LINE_CAP - 1].rstrip() + "…"


def hit(area: str, text: str, source: str, terms: list[str] | None = None, **extra) -> dict:
    """One hit: its area, the text, where it came from, and how many terms it holds."""
    row = {"area": area, "text": _clip(text), "source": source,
           "score": score(text, terms) if terms is not None else 1}
    row.update({key: value for key, value in extra.items() if value is not None})
    return row


_BULLET = re.compile(r"^(?:[-*+]|\d+\.)\s+")


def _lines(area: str, rel: str, text: str, terms: list[str], prefix: str = "") -> list[dict]:
    out = []
    for number, line in enumerate(text.splitlines(), 1):
        if line.strip() and score(line, terms):
            out.append(hit(area, _BULLET.sub("", line.strip()), f"{prefix}{rel}:{number}", terms))
    return out


# The areas --------------------------------------------------------------------------------------------------------


def read_sot(project: Path, state: dict, names, terms: list[str], reader: Reader) -> list[dict]:
    """Notes (title, passages, know blocks), facts, decisions and assumptions from the fold, and kept AI notes."""
    out = []
    for note in sorted(state["notes"].values(), key=lambda item: item["note"]):
        page = note_rel(note["note"])
        title = note.get("title") or ""
        if score(title, terms):
            out.append(hit("sot", title, page, terms, id=note["note"]))
        for passage in note.get("passage_list") or []:
            blob = " ".join(str(passage.get(key) or "") for key in ("quote", "answers"))
            if score(blob, terms):
                out.append(hit("sot", passage.get("quote") or blob, f"{page} {passage['id']}", terms,
                               id=note["note"], weak=passage.get("weak")))
        for block in note.get("know") or []:
            blob = f"{block.get('heading') or ''}: {block.get('body') or ''}"
            if score(blob, terms):
                out.append(hit("sot", blob, f"{page} know", terms, id=note["note"]))
    for fact in sorted(state["facts"].values(), key=lambda item: item["fact"]):
        if score(fact.get("quote") or "", terms):
            out.append(hit("sot", fact.get("quote") or "", fact["fact"], terms, id=fact["fact"]))
    for decision in sorted(state["decisions"].values(), key=lambda item: item["decision"]):
        blob = " ".join(str(decision.get(key) or "") for key in ("question", "chosen", "why", "accepting", "check"))
        if score(blob, terms):
            later = decision.get("superseded_by")
            shown = decision.get("chosen") or blob
            out.append(hit("sot", shown + (f" (superseded by {names.short(later)})" if later else ""),
                           decision["decision"], terms, id=decision["decision"]))
    for row in sorted(state["assumptions"].values(), key=lambda item: item["assumption"]):
        if score(row.get("text") or "", terms):
            out.append(hit("sot", row.get("text") or "", row["assumption"], terms, id=row["assumption"]))
    folder = project / kit_names.AI_NOTES_DIR
    if folder.is_dir():
        for path in sorted(folder.glob("*.md")):
            text = reader.text(path)
            if text is None:
                continue
            rel = f"{kit_names.AI_NOTES_DIR}/{path.name}"
            for row in _lines("sot", rel, text, terms):
                row["weak"] = "ai-summary"
                row["id"] = path.stem
                out.append(row)
    return out


def spec_files(project: Path, slug: str | None = None) -> list[tuple[str, Path]]:
    root = project / spec_dir()
    if not root.is_dir():
        return []
    out = []
    for folder in sorted(path for path in root.iterdir() if path.is_dir()):
        if slug is not None and folder.name != slug:
            continue
        for name in ("spec.md", "plan.md"):
            path = folder / name
            if path.is_file():
                out.append((f"{spec_dir(folder.name)}/{name}", path))
    return out


def read_specs(project: Path, terms: list[str], reader: Reader) -> list[dict]:
    out = []
    for rel, path in spec_files(project):
        text = reader.text(path)
        if text is not None:
            for row in _lines("specs", rel, text, terms):
                row["spec"] = rel.split("/")[-2]
                out.append(row)
    return out


def system_pages(project: Path) -> list[tuple[str, Path]]:
    root = project / kit_names.SYSTEM_DIR
    if not root.is_dir():
        return []
    return [(f"{kit_names.SYSTEM_DIR}/{path.relative_to(root).as_posix()}", path)
            for path in sorted(root.rglob("*.md")) if path.is_file() and not path.is_symlink()]


def read_system(project: Path, terms: list[str], reader: Reader) -> tuple[list[dict], list[dict]]:
    """The system notes and the glossary, apart."""
    system, glossary = [], []
    for rel, path in system_pages(project):
        text = reader.text(path)
        if text is None:
            continue
        area = "glossary" if rel == GLOSSARY else "system"
        (glossary if area == "glossary" else system).extend(_lines(area, rel, text, terms))
    return system, glossary


def code_place(project: Path, repo_name: str | None) -> tuple[Path | None, list[str], str]:
    """The work tree to grep, the pathspecs it leaves out, and a plain line when there is none."""
    from crav1_2 import ship_git as sg  # noqa: PLC0415

    try:
        root, _name = sg.code_root(project, repo_name)
    except EngineError as exc:
        return None, [], exc.message
    excludes = []
    try:
        inside = Path(project).resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        inside = None
    if inside is not None:
        lead = "" if inside in ("", ".") else inside + "/"
        excludes = [f":(exclude){lead}{kit_names.CONTENT_ROOT}", f":(exclude){lead}{kit_names.PROJECT_DIR}"]
    return root, excludes, ""


def grep(root: Path, terms: list[str], excludes: list[str], reader: Reader, *, fixed: bool = True) -> list[tuple]:
    """``git grep`` lines as (path, line number, text); argument lists, no shell, a timeout, the size cap."""
    if not terms:
        return []
    cmd = ["git", "-C", str(root), "grep", "-n", "-I", "-i", "--untracked", "--no-color"]
    cmd += ["-F"] if fixed else ["-E"]
    for term in terms:
        cmd += ["-e", term]
    cmd += ["--", ".", *excludes]
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=GREP_TIMEOUT, check=False,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return []
    if done.returncode not in (0, 1):
        return []
    data = done.stdout
    if not reader.take(min(len(data), FILE_CAP)):
        return []
    if len(data) > FILE_CAP:
        data = data[:FILE_CAP]
        reader.capped = True
    out = []
    for raw in data.decode("utf-8", "replace").splitlines():
        path, sep, rest = raw.partition(":")
        number, sep2, text = rest.partition(":")
        if sep and sep2 and number.isdigit():
            out.append((path, int(number), text))
    return out


def read_code(project: Path, repo_name: str | None, terms: list[str], reader: Reader) -> tuple[list[dict], str]:
    root, excludes, why = code_place(project, repo_name)
    if root is None:
        return [], why
    prefix = f"{repo_name}:" if repo_name else ""
    rows = [hit("code", text.strip(), f"{prefix}{path}:{number}", terms, path=path, line=number)
            for path, number, text in grep(root, terms, excludes, reader)]
    return rows, ""


def task_state(rec: dict) -> str:
    if rec.get("removed"):
        return "removed"
    result = (rec.get("verify") or {}).get("result") if isinstance(rec.get("verify"), dict) else rec.get("verify")
    if result:
        return f"verify {result}"
    return "done, not verified" if rec.get("done") else "open"


def slice_slugs(state: dict) -> dict[str, str]:
    """Every slice id and its slug; a slug made twice keeps both ids, so no item of it is lost."""
    return {rec["slice"]: rec["slug"] for rec in (state.get("slices") or {}).values() if rec.get("slug")}


def read_log(state: dict, names, terms: list[str], *, spec: str | None = None) -> list[dict]:
    """Questions (with their holds), tasks, findings, nominations and pull request threads from the fold. With
    ``spec``, every question, task and nomination of that spec is a hit, whatever its words."""
    slugs = slice_slugs(state)

    def matches(blob: str, slice_id: str | None = None) -> bool:
        return bool(score(blob, terms)) or (spec is not None and slugs.get(slice_id) == spec)

    out = []
    for rec in sorted((state.get("questions") or {}).values(), key=lambda item: (item.get("at", ""), item["question"])):
        if rec.get("missing") or not rec.get("text"):
            continue
        blob = rec["text"] + " " + str(rec.get("answer") or "")
        if matches(blob, rec.get("slice")):
            holds = rec.get("holds") or []
            status = rec.get("status") or "open"
            mark = f"{status}" + (f", held ({', '.join(hold['scope'] for hold in holds)})" if holds else "")
            out.append(hit("log", f"{rec['text']} ({mark})", rec["question"], terms, id=rec["question"],
                           kind="question", status=status, held=bool(holds), spec=slugs.get(rec.get("slice"))))
    for rec in sorted((state.get("tasks") or {}).values(), key=lambda item: (item.get("at", ""), item["task"])):
        if rec.get("missing") or not rec.get("label"):
            continue
        if matches(rec["label"], rec.get("slice")):
            out.append(hit("log", f"{rec['label']} ({task_state(rec)})", rec["task"], terms,
                           id=rec["task"], kind="task", status=task_state(rec), spec=slugs.get(rec.get("slice"))))
    reviews = state.get("reviews") or {}
    for rec in sorted((state.get("findings") or {}).values(), key=lambda item: item.get("position", 0)):
        if rec.get("missing") or not rec.get("text"):
            continue
        blob = rec["text"] + " " + str(rec.get("where") or "")
        if score(blob, terms):
            check = (reviews.get(rec.get("review")) or {}).get("check")
            out.append(hit("log", f"{rec['text']} ({rec.get('severity', '')}, {rec.get('state', '')})",
                           rec["finding"], terms, id=rec["finding"], kind="finding",
                           status=rec.get("state"), check=check))
    for rec in sorted((state.get("nominations") or {}).values(), key=lambda item: item.get("position", 0)):
        if rec.get("missing") or not rec.get("text"):
            continue
        if matches(rec["text"], rec.get("slice")):
            status = "closed" if rec.get("closed") else "open"
            out.append(hit("log", f"{rec['text']} ({rec.get('kind', '')}, {status})", rec["nomination"],
                           terms, id=rec["nomination"], kind="nomination", status=status,
                           spec=slugs.get(rec.get("slice"))))
    for key, rec in sorted((state.get("threads") or {}).items()):
        blob = str(rec.get("thread") or "") + " " + str(rec.get("reply") or "")
        if score(blob, terms):
            out.append(hit("log", f"{rec.get('thread')} ({rec.get('status')})", f"pull request thread {key}", terms,
                           id=key, kind="thread", status=rec.get("status"), owner=rec.get("for")))
    return out


_ROW = re.compile(r"^\|(.+)\|\s*$")


def read_live(project: Path, terms: list[str], reader: Reader, *, every: bool = False) -> list[dict]:
    """The saved environments page: each matching row, with the date it was last read (its Last seen cell)."""
    from crav1_2.generated import ENV_VIEW  # noqa: PLC0415

    path = project / ENV_VIEW
    text = reader.text(path) if path.is_file() else None
    if text is None:
        return []
    out = []
    for number, line in enumerate(text.splitlines(), 1):
        match = _ROW.match(line.strip())
        if not match:
            continue
        cells = [cell.strip() for cell in match.group(1).split("|")]
        if len(cells) < 6 or cells[0] in ("Environment", "(none)") or set(cells[0]) <= set("- "):
            continue
        if not every and not score(line, terms):
            continue
        date = cells[5] if cells[5] not in ("", "-") else None
        shown = f"{cells[0]}: production {cells[4]}" + (f", branch {cells[1]}" if cells[1] != "-" else "")
        row = hit("live", shown + (f" (read {date})" if date else ""), f"{ENV_VIEW}:{number}", terms, date=date)
        if every:
            row["score"] = max(row["score"], 1)
        out.append(row)
    return out


# One pass -------------------------------------------------------------------------------------------------------


def gather(project: Path, terms: list[str], *, repo_name: str | None = None, areas=AREAS,
           state: dict | None = None, live_every: bool = False, spec: str | None = None) -> dict:
    """Every area's hits for the terms, in one pass with the size cap. Reads only."""
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.refs import names_for  # noqa: PLC0415
    from crav1_2.repo import read_events  # noqa: PLC0415

    if state is None:
        state = fold_events(read_events(project))
    names = names_for(project, state=state)
    reader = Reader()
    found: dict[str, list[dict]] = {area: [] for area in AREAS}
    notes = []
    if "sot" in areas:
        found["sot"] = read_sot(project, state, names, terms, reader)
    if "specs" in areas:
        found["specs"] = read_specs(project, terms, reader)
    if "system" in areas or "glossary" in areas:
        system, glossary = read_system(project, terms, reader)
        found["system"] = system if "system" in areas else []
        found["glossary"] = glossary if "glossary" in areas else []
    if "code" in areas:
        found["code"], why = read_code(project, repo_name, terms, reader)
        if why:
            notes.append(f"Code not read: {why}")
    if "log" in areas:
        found["log"] = read_log(state, names, terms, spec=spec)
    if "live" in areas:
        found["live"] = read_live(project, terms, reader, every=live_every)
    return {"hits": found, "notes": notes, "capped": reader.capped, "read_bytes": reader.used, "state": state,
            "names": names}


def rank(rows: list[dict], cap: int = PER_AREA) -> list[dict]:
    """Focus hits first, then most terms, in a stable order; at most ``cap``."""
    ordered = sorted(enumerate(rows), key=lambda item: (not item[1].get("first"), -item[1]["score"], item[0]))
    return [row for _index, row in ordered][:cap]


def answer_text(title: str, hits: dict[str, list[dict]], order=AREAS, lead: list[str] | None = None,
                tail: list[str] | None = None) -> str:
    lines = [f"# What we know: {title}", ""]
    lines += lead or []
    cited = [area for area in order if hits.get(area)]
    if cited:
        lines.append("Answer from: " + ", ".join(LABELS[area] for area in cited) + ".")
    else:
        lines.append("Nothing in the notes, specs, system notes, glossary, code, event log or saved reads mentions "
                     "it.")
    for area in cited:
        lines += ["", f"## From {LABELS[area]}"]
        for row in hits[area]:
            weak = f" ({row['weak']})" if row.get("weak") else ""
            lines.append(f"- {row['text']}{weak} · `{row['source']}`")
    lines += [""] + (tail or []) + ["Read-only: wrote nothing."]
    return "\n".join(lines).rstrip("\n") + "\n"


def _packet(hits: dict[str, list[dict]]) -> dict[str, list[dict]]:
    keep = ("area", "text", "source", "score", "id", "kind", "status", "spec", "weak", "date", "check", "path",
            "line")
    return {area: [{key: row[key] for key in keep if key in row} for row in rows] for area, rows in hits.items()}


def _count(n: int) -> str:
    return f"{n} hit{'s' if n != 1 else ''}"


def _plural_areas(areas) -> str:
    shown = [LABELS[area] for area in areas]
    return shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1]


def stand(project: Path, state: dict, slug: str, reader: Reader) -> dict[str, list[dict]]:
    """The where-we-stand lens: the spec's own headings, and its questions, tasks and nominations on the log."""
    from crav1_2.refs import names_for  # noqa: PLC0415

    specs = []
    for rel, path in spec_files(project, slug):
        text = reader.text(path)
        for number, line in enumerate((text or "").splitlines(), 1):
            if line.startswith("#"):
                specs.append(hit("specs", line.lstrip("# ").strip(), f"{rel}:{number}", spec=slug))
    return {"specs": specs, "log": read_log(state, names_for(project, state=state), [], spec=slug)}


def focus_hits(project: Path, state: dict, focus: str, reader: Reader) -> dict[str, list[dict]]:
    """What a focus option puts first: kept security findings and the security page, or what is still pending."""
    from crav1_2.generated import SECURITY_VIEW  # noqa: PLC0415
    from crav1_2.refs import names_for  # noqa: PLC0415

    names = names_for(project, state=state)
    every = read_log(state, names, [""])  # the empty term is in every text: every log item
    out: dict[str, list[dict]] = {}
    if focus == "focus-security":
        out["log"] = [row for row in every if row.get("kind") == "finding" and row.get("check") == "security"
                      and row.get("status") == "kept" and not (state["findings"].get(row["id"]) or {}).get("closed")]
        path = project / SECURITY_VIEW
        text = reader.text(path) if path.is_file() else None
        out["system"] = [hit("system", _BULLET.sub("", line.strip()), f"{SECURITY_VIEW}:{number}")
                         for number, line in enumerate((text or "").splitlines(), 1)
                         if line.strip() and not line.startswith(("<!--", "#", "|"))]
    else:
        out["log"] = [row for row in every
                      if (row.get("kind") == "question" and (row.get("status") == "open" or row.get("held")))
                      or (row.get("kind") == "task" and row.get("status") not in ("removed", "verify verified"))]
    for rows in out.values():
        for row in rows:
            row["first"] = True
    return out


def mine(project: Path, events: list[dict]) -> tuple[str | None, set[str]]:
    """The caller (git ``user.name``) and every item id named by the events written for them (``repo.by_user``)."""
    from crav1_2.repo import by_user, git_user  # noqa: PLC0415

    user = git_user(project)
    ids: set[str] = set()
    for event in by_user(events, user):
        for value in (event.get("data") or {}).values():
            for item in value if isinstance(value, list) else [value]:
                if isinstance(item, str):
                    ids.add(item)
    return user, ids


def only_mine(hits: dict[str, list[dict]], state: dict, user: str | None, ids: set[str]) -> dict[str, list[dict]]:
    """Only the hits the log says were written for the caller; a file with no writer on the log is left out."""
    slugs = slice_slugs(state)
    out = {}
    for area, rows in hits.items():
        kept = []
        for row in rows:
            if row.get("kind") == "thread":
                keep = bool(user) and row.get("owner") == user
            elif area == "specs":
                keep = any(slugs.get(item) == row.get("spec") for item in ids)
            else:
                keep = row.get("id") in ids
            if keep:
                kept.append(row)
        out[area] = kept
    return out


def _merge(base: dict[str, list[dict]], extra: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """``extra`` before ``base`` per area, each source once."""
    out = {}
    for area in AREAS:
        seen, rows = set(), []
        for row in (extra.get(area) or []) + (base.get(area) or []):
            key = (row["source"], row["text"])
            if key not in seen:
                seen.add(key)
                rows.append(row)
        out[area] = rows
    return out


def parse(words: list[str]) -> dict:
    """The question or target, the lens, and the options, out of the words after ``known read``."""
    rest, lens, options, yes = [], None, [], False
    index = 0
    while index < len(words):
        word = words[index]
        if word == "lens" and index + 1 < len(words) and words[index + 1] in LENSES:
            if lens:
                raise EngineError("Refused: say one lens.")
            lens = words[index + 1]
            index += 2
            continue
        if word in OPTIONS:
            if word not in options:
                options.append(word)
        elif word == "yes" and index == len(words) - 1:
            yes = True
        else:
            rest.append(word)
        index += 1
    if all(option in options for option in FOCUS):
        raise EngineError("Refused: say focus-security or focus-pending, not both.")
    if yes and LIVE not in options:
        raise EngineError(f"Refused: yes goes with {LIVE}: it saves the marks the live read found. Words: {USAGE}.")
    return {"question": " ".join(rest).strip(), "lens": lens, "options": options, "yes": yes}


def live_read(project: Path, repo_name: str | None, yes: bool) -> dict:
    """read-live-now: run read-environment first (``env read``, the production guard on every name), then say what
    it found. Without yes it previews and writes nothing; with yes it marks and rebuilds the environments page."""
    from crav1_2 import env  # noqa: PLC0415

    try:
        result = env.read_word(project, [], repo_name, yes)
    except EngineError as exc:
        return {"ran": False, "wrote": False, "stopped": [], "text": f"Not read live: {exc.message}", "ending": ""}
    return {"ran": True, **result}


def card() -> dict:
    """No question and no target: the words card of the skill, from the words table, and nothing else."""
    from crav1_2 import words as wt  # noqa: PLC0415

    return {"wrote": False, "card": True, "text": wt.card_text("what-do-we-know")}


def known_read(project: Path, words: list[str], repo_name: str | None = None) -> dict:
    """``known read [<question or target>] [lens <word>] [options]``. Writes nothing.

    With no lens the answer is wide: every area. A lens reads its primary areas first; with fewer than ``THIN``
    hits there it widens across the other areas and says so. With no question, no target and no focus, the card.
    """
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events, require_init  # noqa: PLC0415

    require_init(project)
    asked = parse(words)
    question, lens, options = asked["question"], asked["lens"], asked["options"]
    focus = next((option for option in options if option in FOCUS), None)
    if lens and LENSES[lens][1] and not question:
        raise EngineError(f"Refused: {lens} takes a target, as in `{lens} feed-intake`. Words: {USAGE}.")
    if not question and not lens and not focus and LIVE not in options:
        return card()
    # The live read runs first, before anything is cited (A10 D6); only then is the saved page read.
    live = live_read(project, repo_name, asked["yes"]) if LIVE in options else None
    # With a live read the saved page is read once, after it, for every row.
    wide = AREAS if live is None else tuple(area for area in AREAS if area != "live")
    events = read_events(project)
    state = fold_events(events)
    terms = terms_of(question)
    reader = Reader()
    lead: list[str] = []
    order = list(AREAS)
    widened = False
    primary: tuple[str, ...] = ()
    found_first = 0
    if lens:
        primary = LENSES[lens][0]
        if lens == "where-we-stand":
            first = stand(project, state, question, reader)
        elif lens == "explain-code":
            first = {"code": code_walk(project, repo_name, question, reader)}
        elif lens == "explain-system" and not question:
            first = system_outline(project, reader)
        else:
            first = gather(project, terms, repo_name=repo_name, areas=primary, state=state)["hits"]
        found_first = sum(len(first.get(area) or []) for area in primary)
        if found_first < THIN:
            widened = True
            found = gather(project, terms, repo_name=repo_name, state=state, areas=wide)
            hits = _merge(found["hits"], first)
        else:
            found = {"notes": [], "capped": False}
            hits = {area: list(first.get(area) or []) if area in primary else [] for area in AREAS}
        order = list(primary) + [area for area in AREAS if area not in primary]
    else:
        found = gather(project, terms, repo_name=repo_name, state=state, areas=wide)
        hits = found["hits"]
    if focus:
        hits = _merge(hits, focus_hits(project, state, focus, reader))
        lead_areas = ("system", "log") if focus == "focus-security" else ("log",)
        order = list(lead_areas) + [area for area in order if area not in lead_areas]
        lead.append("Kept security findings and the security page come first." if focus == "focus-security"
                    else "Open questions, holds and tasks not yet verified come first.")
    if "only-mine" in options:
        user, ids = mine(project, events)
        hits = only_mine(hits, state, user, ids)
        lead.append(f"Only what the log says was written for {user or 'nobody (git has no user.name)'}; code, "
                    "system notes and the glossary have no writer on the log, so they are left out.")
    if live is not None:
        hits["live"] = read_live(project, terms, reader, every=True)
        order = ["live"] + [area for area in order if area != "live"]
        lead += live_lines(live, asked["yes"], bool(hits["live"]))
    if lens == "explain-system":
        missing = missing_from_picture(project, state, reader)
        if missing:
            lead.append("Specs the system notes do not mention yet: " + ", ".join(missing) + ".")
    if lens == "explain-code" and hits.get("code"):
        lead.append("The code hits are in run order: the entry point first, then each step as it runs.")
    hits = {area: rank(rows, WALK_CAP if lens == "explain-code" and area == "code" else PER_AREA)
            for area, rows in hits.items()}
    cited = [area for area in order if hits.get(area)]
    if widened:
        others = [area for area in cited if area not in primary]
        lead.insert(0, f"The {lens} lens found little in {_plural_areas(primary)} ({_count(found_first)}), so the "
                       "answer "
                       "widened across the other areas" + (f": {_plural_areas(others)}." if others else
                                                           ", and they hold nothing more either."))
    tail = list(found.get("notes") or [])
    if found.get("capped") or reader.capped:
        tail.append("The read stopped at its size cap; narrow the question for the rest.")
    if live is None and (widened or not lens):
        tail.append(LIVE_OFFER)
    title = question or ("the system" if lens == "explain-system" else
                         (focus or "the environments now").replace("-", " "))
    wrote = bool(live and live.get("wrote"))
    text = answer_text(title, hits, order=order, lead=lead, tail=tail)
    if wrote:
        text = text.replace("Read-only: wrote nothing.\n", "Wrote only what read-environment writes: the new marks "
                                                           "and the environments page.\n")
    out = {"wrote": wrote, "card": False, "question": question, "lens": lens, "options": options,
           "terms": terms, "widened": widened, "primary": list(primary), "areas": cited,
           "hits": _packet(hits), "capped": bool(found.get("capped") or reader.capped), "text": text}
    if live is not None:
        out["live"] = {key: live.get(key) for key in ("ran", "marks", "stopped", "unread", "new", "appended")
                       if key in live}
        if not asked["yes"] and live.get("new"):
            out["ending"] = live.get("ending") or ""
    return out


def live_lines(live: dict, yes: bool, cited: bool) -> list[str]:
    """What the live read did, before the answer cites it."""
    from crav1_2.generated import ENV_VIEW  # noqa: PLC0415

    lines = ["Read live first, through read-environment (names only; the production guard ran on every name):"]
    lines += [f"  {line}" for line in str(live.get("text") or "").splitlines() if line.strip()]
    if not live.get("ran"):
        return lines
    if yes or not live.get("new"):
        lines.append(f"Cited from `{ENV_VIEW}`, each row with the date it was last read." if cited else
                     f"`{ENV_VIEW}` holds no environment yet.")
    else:
        lines.append(f"The new marks are not saved yet: say yes to save them; only then does the answer cite them "
                     f"from `{ENV_VIEW}`. The rows below are the saved ones, with their dates.")
    return lines


# explain-system (C139) --------------------------------------------------------------------------------------------


def system_outline(project: Path, reader: Reader) -> dict[str, list[dict]]:
    """The whole-system ask: every system page's headings and top-level points, and the glossary's terms."""
    out: dict[str, list[dict]] = {"system": [], "glossary": []}
    for rel, path in system_pages(project):
        text = reader.text(path)
        area = "glossary" if rel == GLOSSARY else "system"
        for number, line in enumerate((text or "").splitlines(), 1):
            if line.startswith(("#", "- ")) and not line.startswith("<!--"):
                out[area].append(hit(area, _BULLET.sub("", line.lstrip("# ").strip()), f"{rel}:{number}"))
    return out


def missing_from_picture(project: Path, state: dict, reader: Reader) -> list[str]:
    """The 2.0 specs no system page mentions, by slug or by its words."""
    from crav1_2 import view_model as vm  # noqa: PLC0415

    blob = " ".join((reader.text(path) or "") for _rel, path in system_pages(project)).lower()
    if not blob:
        return []
    return [slug for slug in sorted(vm.slices_by_slug(state))
            if slug not in blob and slug.replace("-", " ") not in blob]


# explain-code (C141) ----------------------------------------------------------------------------------------------

_DEF = re.compile(r"^\s*(?:async\s+)?(?:def|class|function|func|sub|fn)\s+([A-Za-z_][A-Za-z0-9_]*)|"
                  r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:async\s*)?(?:function|\()")
_ENTRY = re.compile(r"^if __name__ == ['\"]__main__['\"]|^main\(\)")
_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def code_walk(project: Path, repo_name: str | None, target: str, reader: Reader) -> list[dict]:
    """A file, a function or a diff, as steps in run order, each with its file and line. Reads only."""
    root, excludes, _why = code_place(project, repo_name)
    if root is None:
        return []
    prefix = f"{repo_name}:" if repo_name else ""
    words = target.split()
    if words and words[0] == "diff":
        return _diff_walk(root, words[1:], excludes, reader, prefix)
    path = (root / target).resolve()
    inside = path == root.resolve() or root.resolve() in path.parents
    if inside and path.is_file():
        return _file_walk(root, path, reader, prefix)
    if _NAME.fullmatch(target):
        return _function_walk(root, target, excludes, reader, prefix)
    return []


def _file_walk(root: Path, path: Path, reader: Reader, prefix: str) -> list[dict]:
    """The entry point first, then the top-level steps in file order: what runs on load, and each definition."""
    rel = path.relative_to(root.resolve()).as_posix()
    text = reader.text(path) or ""
    entry, steps = [], []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith(("#", "//", "/*", "*")):
            continue
        if _ENTRY.match(line):
            entry.append(hit("code", f"entry point: {line.strip()}", f"{prefix}{rel}:{number}", kind="entry"))
        elif not line[0].isspace():
            found = _DEF.match(line)
            what = f"defines {found.group(1) or found.group(2)}" if found else "runs on load"
            steps.append(hit("code", f"{what}: {line.strip()}", f"{prefix}{rel}:{number}", kind="step"))
    return entry + steps


def _function_walk(root: Path, name: str, excludes: list[str], reader: Reader, prefix: str) -> list[dict]:
    """Where the function is defined, then the places that call it."""
    escaped = re.escape(name)
    defs = grep(root, [rf"(def|class|function|func|sub|fn)[[:space:]]+{escaped}([^A-Za-z0-9_]|$)",
                       rf"(const|let|var)[[:space:]]+{escaped}[[:space:]]*="], excludes, reader, fixed=False)
    places = {(path, number) for path, number, _text in defs}
    calls = [row for row in grep(root, [name + "("], excludes, reader) if (row[0], row[1]) not in places]
    out = [hit("code", f"defined: {text.strip()}", f"{prefix}{path}:{number}", kind="definition")
           for path, number, text in defs]
    out += [hit("code", f"called: {text.strip()}", f"{prefix}{path}:{number}", kind="call")
            for path, number, text in calls]
    return out


_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@ ?(.*)$")


def _diff_walk(root: Path, refs: list[str], excludes: list[str], reader: Reader, prefix: str) -> list[dict]:
    """Each changed file and hunk of ``git diff`` (the work tree against HEAD, or against the ref named)."""
    if len(refs) > 1 or any(ref.startswith("-") for ref in refs):
        raise EngineError("Refused: explain-code diff takes at most one ref, as in `diff main`.")
    cmd = ["git", "-C", str(root), "diff", "--no-color", "--unified=0", *refs, "--", ".", *excludes]
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=GREP_TIMEOUT, check=False, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return []
    data = done.stdout[:FILE_CAP] if done.returncode == 0 else b""
    if not reader.take(len(data)):
        return []
    out, path, number, shown = [], None, 0, set()
    for line in data.decode("utf-8", "replace").splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
        elif path and (match := _HUNK.match(line)):
            number, shown = int(match.group(1)), set()
            context = match.group(3).strip()
            out.append(hit("code", f"changed in {path}" + (f" ({context})" if context else ""),
                           f"{prefix}{path}:{number}", kind="hunk"))
        elif path and line[:1] in ("+", "-") and not line.startswith(("+++", "---")) and line[0] not in shown:
            # The first removed and the first added line of each hunk.
            shown.add(line[0])
            out.append(hit("code", f"{'adds' if line[0] == '+' else 'removes'}: {line[1:].strip()}",
                           f"{prefix}{path}:{number}", kind="change"))
    return out


# explain-tech keep-note (C140, A10 D10) --------------------------------------------------------------------------

_SLUG_PART = re.compile(r"[^a-z0-9]+")


def tech_slug(technology: str) -> str:
    slug = _SLUG_PART.sub("-", technology.lower()).strip("-")
    if not slug:
        raise EngineError("Refused: keep-note takes the technology, as in `keep-note postgres`.")
    return slug[:60].strip("-")


def keep_note(project: Path, words: list[str], payload: dict | None, repo_name: str | None = None) -> dict:
    """``known keep-note <technology> [in <slug>] [yes]``: one note under the AI notes folder, marked ai-summary.

    The text is the explanation given in chat (``{"text": ...}`` on stdin), redacted for secrets; the note lists
    where the project uses the technology. With ``in <slug>`` the note is linked to that spec by one
    ``note.marked`` (used_by ``spec <slug>``, the link a spec written from notes uses). Without yes it previews and
    writes nothing. Nothing is written outside the AI notes folder but that one event.
    """
    from crav1_2 import paths  # noqa: PLC0415
    from crav1_2 import view_model as vm  # noqa: PLC0415
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.redact import redact_text  # noqa: PLC0415
    from crav1_2.repo import append_events, read_events, require_init  # noqa: PLC0415
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.ship_git import event  # noqa: PLC0415

    require_init(project)
    words = list(words)
    yes = bool(words) and words[-1] == "yes"
    if yes:
        words = words[:-1]
    slug = None
    if "in" in words:
        at = words.index("in")
        if at + 1 >= len(words):
            raise EngineError("Refused: in takes a spec slug, as in `in feed-intake`.")
        slug = words[at + 1]
        words = words[:at] + words[at + 2:]
    technology = " ".join(words).strip()
    name = tech_slug(technology)
    state = fold_events(read_events(project))
    if slug is not None and slug not in vm.slices_by_slug(state):
        raise EngineError(f"Refused: {slug} is not a 2.0 spec; in names the spec the note is for.")
    text = str((payload or {}).get("text") or "").strip()
    if yes and not text:
        raise EngineError('Refused: keep-note reads {"text": "<the explanation>"} on stdin.')
    text, kinds = redact_text(text)
    day = now_utc()[:10]
    reader = Reader()
    terms = terms_of(technology)
    where = gather(project, terms, repo_name=repo_name, areas=("code", "specs"), state=state)["hits"]
    places = [row["source"] for area in ("code", "specs") for row in rank(where[area])]
    note_id = f"{day}-{name}"
    rel = f"{kit_names.AI_NOTES_DIR}/{note_id}.md"
    head = [f"# {technology}: where this project uses it", "",
            "Marked: ai-summary. An AI explanation kept after a yes, not a source: check it against the places "
            "below.", f"Kept: {day}." + (f" For spec: {slug}." if slug else ""), ""]
    body = "\n".join(head + [text or "(the explanation given in chat)", "", "## Where this project uses it", ""]
                     + ([f"- `{place}`" for place in places] or ["- (no place found)"])) + "\n"
    target = project / rel
    count = 2
    while target.is_file() and target.read_text(encoding="utf-8") != body:
        note_id = f"{day}-{name}-{count}"
        rel = f"{kit_names.AI_NOTES_DIR}/{note_id}.md"
        target = project / rel
        count += 1
    link = {"note": note_id, "mark": "used_by", "value": f"spec {slug}"} if slug else None
    marks = (state.get("marks") or {}).get(note_id) or []
    linked = bool(link) and any(row.get("mark") == "used_by" and row.get("value") == link["value"] for row in marks)
    lines = [f"Keep this answer as one AI note: `{rel}`, marked ai-summary."]
    if kinds:
        lines.append("Secrets were removed from the text: " + ", ".join(kinds) + ".")
    if link:
        lines.append(f"Link it to spec {slug} with one note.marked (used_by spec {slug})."
                     + (" It is linked already." if linked else ""))
    if not yes:
        from crav1_2 import words as wt  # noqa: PLC0415
        from crav1_2.ending import _check as check_ending  # noqa: PLC0415

        again = wt.command("what-do-we-know", "explain-tech", technology, "keep-note", *(["in", slug] if slug else []))
        ending = f"Run next:\nSay yes to keep it; the skill adds yes to the same words:\n`{again}`\n"
        check_ending(ending)
        return {"wrote": False, "path": rel, "link": link, "text": "\n".join(lines) + "\nWrote nothing.\n",
                "ending": ending}
    wrote = []
    if not (target.is_file() and target.read_text(encoding="utf-8") == body):
        paths.guarded_write(project, rel, body.encode("utf-8"))
        wrote.append(rel)
    appended = []
    if link and not linked:
        append_events(project, [event("note.marked", link)])
        appended.append("note.marked")
    done = (f"Kept `{rel}`." if wrote else f"`{rel}` was kept already.") + (
        f" Linked to spec {slug}." if appended else "")
    removed = f"Secrets were removed from the text: {', '.join(kinds)}.\n" if kinds else ""
    return {"wrote": bool(wrote or appended), "path": rel, "link": link, "pages": wrote, "appended": appended,
            "text": removed + done + "\n"}


def known_word(project, args: list[str], payload: dict | None = None) -> dict:
    """``known read ...`` and ``known keep-note ...`` (2.0.0-alpha.41)."""
    from crav1_2.ship_git import take_repo  # noqa: PLC0415

    if not args or args[0] not in ("read", "keep-note"):
        raise EngineError(f"Refused: known takes a word: read or keep-note. Words: {USAGE}.")
    rest, name = take_repo(list(args[1:]))
    if args[0] == "keep-note":
        return keep_note(Path(project), rest, payload, name)
    return known_read(Path(project), rest, name)
