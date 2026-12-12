"""`starter apply`: one preview, one yes (2.0.0-alpha.14).

Reads one JSON object: ``paths`` (what to scan) and what the model filled
in: ``notes``, ``outcomes``, ``decisions``, ``place``, ``flags``, ``answers``,
``questions``, ``policy``, ``date``. The script builds the plan from a fresh
scan: each original's outcome (``stored``, ``cited``, ``converted``,
``left-out``), the flagged personal-data items with a recommendation, the
decisions, the questions, and the skips with their reasons.

- ``starter apply`` prints the full plan and writes nothing (as ``import-1x``).
- ``starter apply yes`` refuses while a flagged item has no answer. It writes
  each note through the add-to-sot write path, its originals into
  ``sot/originals/<note id>/`` (secrets removed, flat names, a numbered prefix
  on a clash, text above about 1 MB cited, never a binary; a source binary
  is cited by path, commit and SHA-256; a tracked PDF or Office file is a
  document unless ``{"rule": "source"}`` flips it), ``MANIFEST.tsv``,
  ``read_commit`` on a note that cites code, one ``decision.made`` per
  confirmed decision, the questions and the policy, then the views. It then
  re-reads each original and prints the summary. It never commits.
- ``starter apply two-pass`` writes the plan and the question list to a new
  folder in the system temp folder and stops; ``starter apply yes from
  <folder>`` reads the answers there and finishes.
- A rerun scans against the manifests and writes only new or changed sources.
- In a git repo with commits, the first ``starter apply yes`` also writes the
  starting position (2.0.0-alpha.15): one ``scan.done`` with the visible
  branch tips, so ``/crav1-2-import-source-changes`` starts after it.

A question or a flag names a kind and a place, never the value.

IP addresses (2.0.0-alpha.17) follow ``redact``'s shared rule and the
project's lists: never redacted by default. A public address on neither list
is an address item (A1 upward) shown under "Check these addresses", answered
``keep once``, ``allow address``, ``allow range`` or ``redact`` in the same
reply as the yes. Only the yes changes the lists, after every other check
passed.
"""

from __future__ import annotations

import json
import re
import tempfile
from datetime import datetime
from pathlib import Path

from crav1_2 import event_types
from crav1_2.errors import EngineError
from crav1_2.ids import new_id
from crav1_2.ip_list import address_changes, address_items, item_lines
from crav1_2.redact import PERSONAL, IpLists, load_ip_lists, redact_addresses, redact_text, secret_finds
from crav1_2.schema import FILE_NAME, KINDS, now_utc
from crav1_2.starter_check import labels as labels_check
from crav1_2.starter_check import svg as svg_check
from crav1_2.starter_scan import OUTSIDE, people_finds, scan

# The scan states format facts only (2.0.0-alpha.18). Until the verdicts replace them, the plan still reads the
# alpha.17 kinds, worked out here from the name; removed with the verdicts.
LARGE_TEXT = 1_000_000
_CODE = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".java", ".cs", ".go", ".rb", ".php", ".rs", ".c",
         ".h", ".cpp", ".hpp", ".kt", ".swift", ".scala", ".sh", ".ps1", ".bat", ".sql", ".tf", ".bicep", ".vue",
         ".css", ".scss", ".html", ".htm", ".gradle", ".r", ".m", ".pl", ".lua", ".dart"}
_CONFIG = {".json", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".conf", ".env", ".properties", ".xml", ".config",
           ".ovpn", ".plist", ".editorconfig"}
_TEXT = {".md", ".markdown", ".txt", ".rst", ".adoc", ".csv", ".tsv", ".org", ".tex"}
_DIAGRAM = {".mmd", ".mermaid", ".puml", ".plantuml", ".pu", ".svg", ".dot", ".gv", ".drawio"}


def _legacy(row: dict) -> dict:
    """An alpha.17 row from an alpha.18 scan row: the kind by name, the finds read again, the binary rule."""
    if row.get("_folded"):
        return row
    name = Path(row["path"]).name.lower()
    ext = Path(name).suffix
    kind = row.get("format")
    if kind is None or kind == "message":
        if name == ".env" or name.startswith(".env.") or ext in _CONFIG or name == ".editorconfig":
            kind = "config"
        elif ext in _CODE or name in ("dockerfile", "makefile", "jenkinsfile"):
            kind = "code"
        elif ext in _DIAGRAM:
            kind = "diagram"
        elif ext in _TEXT:
            kind = "text"
        else:
            kind = kind or "other"
    out = {**row, "kind": kind}
    if row["text"]:
        body = Path(row["_abs"]).read_bytes()[:5_000_000].decode("utf-8", errors="ignore")
        out["secrets"] = redact_text(body)[1]
        out["secret_finds"] = secret_finds(body) if out["secrets"] else []
        out["people"] = people_finds(body)
    else:
        tracked = row["inside"] and row["committed"]
        out["source_binary"] = tracked and kind not in _DOCUMENT_KINDS
        if tracked and kind in _DOCUMENT_KINDS:
            out["unclear"] = True
    return out


_DOCUMENT_KINDS = {"word", "spreadsheet", "slides", "pdf", "word-legacy", "spreadsheet-legacy", "slides-legacy",
                   "office-legacy", "mail-binary"}

KEYS = ("paths", "date", "notes", "outcomes", "decisions", "place", "flags", "answers", "questions", "policy")
OUTCOMES = ("stored", "cited", "converted", "left-out")
# not-personal (2.0.0-alpha.17): the find is not personal data; kept as written, needs no place, counted apart.
ANSWERS = ("keep", "redact", "leave-out", "not-personal")
ANSWER_WORDS = "keep, redact, leave-out or not-personal"
# Text kinds that stay documents under a code folder (2.0.0-alpha.17); Office and PDF files are binaries.
DOCUMENT_TEXT = ("text", "diagram", "message")
# ID, bank, card and birth date: redact, with no keep recommendation. Email and phone follow the place.
# An IP address is never redacted by default (2.0.0-alpha.17): see the address items below.
ALWAYS_REDACT = ("iban", "card", "id-number", "birth-date", "special-category")
MAX_LISTED = 50  # lines per preview list, then "... and N more"
MAX_SUMMARY = 100  # stored originals named in the yes summary
NOT_LEGAL = ("Not legal advice. Removing something after a push means rewriting history, so the check runs "
             "before anything is written.")


def apply_word(repo: Path, words: list[str], payload: dict | None) -> dict:
    if words[:2] == ["yes", "from"] and len(words) == 3:
        return _write(repo, _from_folder(Path(words[2])))
    if words not in ([], ["yes"], ["two-pass"]):
        raise EngineError("Refused: starter apply takes yes, two-pass, or yes from <folder>.")
    payload = _payload(payload)
    if words == ["two-pass"]:
        return _two_pass(repo, payload)
    if words == ["yes"]:
        return _write(repo, payload)
    plan = build_plan(repo, payload)
    return {"wrote": False, "plan": _public(plan), "text": preview_text(plan)}


def _payload(payload: dict | None) -> dict:
    if not isinstance(payload, dict):
        raise EngineError("Refused: starter apply reads one JSON object with paths.")
    extra = sorted(set(payload) - set(KEYS))
    if extra:
        raise EngineError(f"Refused: starter apply has no field {extra[0]}. Fields: {', '.join(KEYS)}.")
    paths = payload.get("paths")
    if not isinstance(paths, list) or not paths or any(not isinstance(item, str) for item in paths):
        raise EngineError("Refused: paths must list what to scan.")
    return payload


# The plan.
def build_plan(repo: Path, payload: dict) -> dict:
    found = scan(repo, payload["paths"], keep_abs=True)
    found["files"] = [_legacy(row) for row in found["files"]]
    lists = load_ip_lists(repo)
    date = str(payload.get("date") or datetime.now().astimezone().date().isoformat())
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise EngineError("Refused: date must be YYYY-MM-DD.")
    overrides = payload.get("outcomes") or {}
    # The owning note is found first, so a source file under a code folder is never planned as stored.
    notes = _parse_notes(payload)
    code_folders = _code_folders(notes, found["files"])
    rows, unchanged = [], []
    for row in found["files"]:
        if row["skip"] or row.get("duplicate_of") or row["kind"] == "message":
            continue
        if row.get("state") == "unchanged":
            unchanged.append(row["path"])
            continue
        folder = _home(notes, row["path"])[1] if row["inside"] else None
        rows.append(_original(repo, row, found["commit"], overrides.get(row["path"]) or {},
                              folder if folder in code_folders else None))
    rows = _group_code(rows)
    notes = _assign(notes, rows)
    _final_names(notes)
    flags = _flags(payload, notes, rows)
    addresses, listed = _addresses(payload, notes, rows, lists)
    decisions, conflicts = _decisions(payload, notes)
    questions = [{"text": _one_line(item.get("text"), "a question"), "where": str(item.get("where") or "")}
                 for item in payload.get("questions") or []] + conflicts
    return {
        "date": date, "commit": found["commit"], "notes": notes, "originals": rows, "flags": flags,
        "decisions": decisions, "questions": questions, "unchanged": unchanged, "gone": found["gone"],
        "skipped": found["skipped"], "policy": payload.get("policy"),
        "handed": found["to_add_to_sot"], "rerun": found["rerun"], "policy_now": _policy_now(repo),
        "duplicates": [(row["path"], row["duplicate_of"]) for row in found["files"] if row.get("duplicate_of")],
        "position": _first_position(repo),
        "blockers": _blockers(repo, notes),
        "untracked": found.get("untracked") or [], "untracked_more": found.get("untracked_more", 0),
        "secret_places": _secret_places(rows, notes),
        "addresses": addresses, "listed_redact": listed, "ip_lists": lists,
    }


def _address_texts(notes: list[dict], rows: list[dict]) -> list[tuple[str, str, bool]]:
    """Every text the yes writes, as (place, text, has lines): stored and converted originals, then each note's
    passages and know blocks."""
    out = []
    for row in rows:
        if row["outcome"] == "stored":
            out.append((row["source"] if row["inside"] else row["name"], _read_source(row), True))
        elif row["outcome"] == "converted":
            for name, path in zip(row.get("final") or row["names"], row.get("texts") or []):
                out.append((name, _read_text(path), True))
    for note in notes:
        for number, passage in enumerate(note["passages"], 1):
            if isinstance(passage, dict):
                text = "\n".join(value for value in passage.values() if isinstance(value, str))
                out.append((f"note {note['slug']} passage {number}", text, False))
        for number, block in enumerate(note["know"], 1):
            if isinstance(block, dict):
                text = "\n".join(value for value in block.values() if isinstance(value, str))
                out.append((f"note {note['slug']} know {number}", text, False))
    return out


def _addresses(payload: dict, notes: list[dict], rows: list[dict], lists: IpLists) -> tuple[list[dict], dict]:
    """The address items (2.0.0-alpha.17), answered in ``answers`` by their A numbers, and where redact-list
    addresses are removed. The rule and the answers are add-to-sot's too (``ip_list``)."""
    return address_items(_address_texts(notes, rows), lists, payload.get("answers") or {})


def _secret_places(rows: list[dict], notes: list[dict]) -> dict:
    """Where a secret is removed, by kind and place, never the value (2.0.0-alpha.17): stored text, converted text
    and note passages, as the yes reads them."""
    places: list[str] = []
    more = 0
    for row in rows:
        if row["outcome"] == "stored":
            label = row["source"] if row["inside"] else row["name"]
            places += [f"{item['kind']} at {label} L{item['line']}" for item in row.get("secret_finds") or []]
            more += row.get("secret_finds_more", 0)
        elif row["outcome"] == "converted":
            for name, path in zip(row.get("final") or row["names"], row.get("texts") or []):
                text = _read_text(path)
                places += [f"{item['kind']} at {name} L{item['line']}" for item in secret_finds(text)]
    for note in notes:
        for number, passage in enumerate(note["passages"], 1):
            quote = str(passage.get("quote") or "") if isinstance(passage, dict) else ""
            places += [f"{item['kind']} at note {note['slug']} passage {number}" for item in secret_finds(quote)]
    return {"places": places, "more": more}


def _blockers(repo: Path, notes: list[dict]) -> list[str]:
    """What the yes would refuse for, found now (2.0.0-alpha.17): the added_by check add-to-sot runs per note."""
    from crav1_2.add_to_sot import added_by_problem  # noqa: PLC0415  the one check, not a copy

    found: list[str] = []
    for note in notes:
        problem = added_by_problem(repo, [item for item in note["passages"] if isinstance(item, dict)])
        if problem and problem.removeprefix("Refused: ") not in found:
            found.append(problem.removeprefix("Refused: "))
    return found


def _first_position(repo: Path) -> dict | None:
    """The first scan.done (2.0.0-alpha.15): later imports of source changes start after it."""
    from crav1_2.source_apply import first_position  # noqa: PLC0415

    return first_position(repo)


def _policy_now(repo: Path) -> dict | None:
    """The latest policy.set in the log, or None. The log keeps the history."""
    if not (repo / ".crav1-2" / "events.jsonl").is_file():
        return None
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events  # noqa: PLC0415

    return fold_events(read_events(repo)).get("policy")


def _original(repo: Path, row: dict, commit: str | None, override: dict, code_folder: str | None = None) -> dict:
    name = Path(row["path"]).name
    item = {"source": row["path"], "inside": row["inside"], "sha256": row["sha256"], "kind": row["kind"],
            "name": name, "note": "", "secrets": list(row.get("secrets") or []), "people": list(row.get("people") or []),
            "secret_finds": list(row.get("secret_finds") or []), "binary": not row["text"], "_abs": row["_abs"]}
    if row.get("secret_finds_more"):
        item["secret_finds_more"] = row["secret_finds_more"]
    rule = _rule(row, commit, override)  # checks rule on every file, not only a tracked binary
    # The folder rule (2.0.0-alpha.17): under a folder a code note owns, every text file that is not a document
    # (a .proto, .csproj, .sln, .axaml, a fixture) is source, cited in place in the folder's one row.
    in_code = code_folder is not None and row["text"] and row["kind"] not in DOCUMENT_TEXT
    if row["kind"] in ("code", "config") or in_code:
        item.update(outcome="cited", note=f"commit {commit}" if commit else "read in place", code=True)
        if code_folder:
            item["group"] = code_folder
    elif rule == "source":
        # Part of the source: read where it is, cited by path, commit and SHA-256, never copied or converted.
        item.update(outcome="cited", note=f"commit {commit}", source_binary=True)
    elif row["text"] and row["size"] > LARGE_TEXT:
        item.update(outcome="cited", note="above 1 MB, read in place")
    elif row["text"] and row["inside"] and not _copy_name_ok(name):
        # A name the copy refuses (.editorconfig, a space, a leading dash) is read in place, never refused at the yes.
        item.update(outcome="cited", note=_cited_note(commit))
    elif row["text"]:
        item.update(outcome="stored", name=_safe_name(name))
    elif row.get("convertible"):
        item.update(_convert(repo, row))
    elif row["kind"] == "image":
        item.update(outcome="left-out", description=f"[Image left out: {name}, not viewed]")
    else:
        item.update(outcome="left-out", description=f"a {row['kind']} file with no faithful text form")
    if row.get("unclear"):
        item["unclear"] = True  # a tracked PDF or Office file: a document unless the yes flips it to source
    _override(item, override, commit)
    if item["outcome"] == "left-out":
        _description(item)
    return item


def _convert(repo: Path, row: dict) -> dict:
    from crav1_2.starter_convert import SUFFIX, convert  # noqa: PLC0415

    folder = Path(tempfile.mkdtemp(prefix="crav1-2-starter-"))
    result = convert(repo, row["_abs"], str(folder / (Path(row["path"]).stem + ".out")))
    if not result["converted"]:
        return {"outcome": "left-out", "description": f"a {row['kind']} file: {result.get('reason')}"}
    outputs = [Path(path) for path in result["outputs"]]
    suffix = SUFFIX[result["kind"]]
    names = [Path(row["path"]).stem + suffix] if len(outputs) == 1 else [path.name for path in outputs]
    names = [_safe_name(name) for name in names]
    note = {"word": "word-for-word check passed", "pdf": "PDF text, compare skipped"}.get(result["kind"], "")
    if result.get("tracked_changes"):
        note = (note + f"; {result['tracked_changes']} tracked changes accepted").lstrip("; ")
    if result.get("comments"):
        note = (note + f"; {len(result['comments'])} comments listed").lstrip("; ")
    return {"outcome": "converted", "texts": [str(path) for path in outputs], "names": names,
            "note": f"to {', '.join(names)}" + (f"; {note}" if note else "")}


def _rule(row: dict, commit: str | None, override: dict) -> str | None:
    """`source` or `document` for a binary tracked unchanged in the commit read; None for any other file.

    A tracked PDF or Office file (`unclear`) is a document by default and any other tracked binary is source.
    `{"rule": "source"}` or a cited outcome flips the first to source; `{"rule": "document"}` or a converted or
    left-out outcome sends a tracked binary to the document rule.
    """
    rule = override.get("rule")
    if rule not in (None, "document", "source"):
        raise EngineError("Refused: rule is source or document, the flip for a tracked binary.")
    tracked = bool(commit) and bool(row.get("source_binary") or row.get("unclear"))
    if rule == "source" and not tracked:
        raise EngineError(f"Refused: {Path(row['path']).name} is not a binary tracked unchanged in the commit read, "
                          "so it is not a source file and cannot be flipped to source.")
    if not tracked:
        return None
    outcome = override.get("outcome")
    if rule is None and outcome in ("converted", "left-out"):
        rule = "document"
    if rule is None and outcome == "cited":
        rule = "source"
    return rule or ("document" if row.get("unclear") else "source")


def _copy_name_ok(name: str) -> bool:
    from crav1_2.add_to_sot import copy_name_ok  # noqa: PLC0415  the yes runs this same check

    return copy_name_ok(name)


def _safe_name(name: str) -> str:
    """A flat name the copy takes: other characters become -, leading dots and dashes go (2.0.0-alpha.17)."""
    if _copy_name_ok(name):
        return name
    clean = re.sub(r"[^A-Za-z0-9._-]", "-", name).lstrip(".-") or "original"
    if len(clean) > 121:
        stem, ext = (clean.rsplit(".", 1) + [""])[:2]
        clean = stem[: 120 - len(ext)] + "." + ext if ext and len(ext) < 20 else clean[:121]
    return clean if _copy_name_ok(clean) else "original-" + clean[:110]


def _cited_note(commit: str | None) -> str:
    return f"commit {commit}" if commit else "read in place"


def _override(item: dict, override: dict, commit: str | None = None) -> None:
    extra = sorted(set(override) - {"outcome", "text_file", "name", "description", "labels", "rule"})
    if extra:
        raise EngineError(f"Refused: an outcome has no field {extra[0]}.")
    outcome = override.get("outcome")
    if outcome is None:
        return
    if outcome not in OUTCOMES:
        raise EngineError("Refused: an outcome is stored, cited, converted or left-out.")
    if item["binary"] and outcome == "stored":
        raise EngineError(f"Refused: {item['name']} is a binary. No binary is stored: cite, convert or leave it out.")
    if item["binary"] and outcome == "cited" and not item.get("source_binary"):
        raise EngineError(f"Refused: {item['name']} is not tracked unchanged in the commit read, so it is not a "
                          "source file: convert it or leave it out.")
    if outcome == "stored" and not _copy_name_ok(item["name"]):
        from crav1_2.add_to_sot import copy_name_refusal  # noqa: PLC0415  the yes gives the same refusal

        raise EngineError(copy_name_refusal(item["name"]))
    if outcome == "cited" and item["outcome"] != "cited":
        item["note"] = _cited_note(commit)  # a cited row always says where it is read
    if outcome != "cited":
        item.pop("code", None)  # no longer read in place, so not in the folder's row
        if item["outcome"] == "cited":
            item["note"] = ""
    item["outcome"] = outcome
    if outcome == "left-out":
        item["description"] = override.get("description") or item.get("description") or ""
    if outcome == "converted" and override.get("text_file"):
        # The host's own text for an image or a PDF: a diagram, a table or the words.
        text_file = Path(str(override["text_file"])).expanduser()
        name = str(override.get("name") or text_file.name)
        if not FILE_NAME.fullmatch(name) or name == "note.md":
            raise EngineError(f"Refused: {name} is not a flat file name.")
        item.update(texts=[str(text_file)], names=[name], note=f"to {name}")
        problems = []
        if override.get("labels"):
            problems += labels_check(Path("/"), [{"diagram": str(text_file), "labels": override["labels"]}])
            if not problems:
                item["note"] += f"; all {len(override['labels'])} labels present"
        if name.lower().endswith(".svg"):
            problems += svg_check(Path("/"), [str(text_file)])
        if problems:
            item.update(outcome="left-out", description=f"a {item['kind']} whose converted text failed the check "
                                                          f"({problems[0]['what']})")
    if outcome == "converted" and not item.get("texts"):
        raise EngineError(f"Refused: {item['source']} has no converted text; give text_file.")


def _description(item: dict) -> None:
    text = " ".join(str(item.get("description") or "").split())
    if not text:
        raise EngineError(f"Refused: {item['name']} is left out and needs a description.")
    if people_finds(text) or redact_text(text)[1]:
        raise EngineError(f"Refused: the description of {item['name']} carries personal data or a secret.")
    item["description"] = text
    item["note"] = (f"{OUTSIDE}; " if not item["inside"] else "") + text


def _group_code(rows: list[dict]) -> list[dict]:
    """Code is cited, not copied: one manifest row per owned code folder, else per top folder, at the commit read."""
    out, groups = [], {}
    for row in rows:
        if row["outcome"] == "cited" and row.get("code") and row["inside"] and "/" in row["source"]:
            top = row.get("group") or row["source"].split("/", 1)[0] + "/"
            group = groups.get(top)
            if group is None:
                group = groups[top] = {**row, "source": top, "sha256": "-", "name": top, "files": []}
                out.append(group)
            group["files"].append(row["source"])
            group["secrets"] = sorted(set(group["secrets"]) | set(row["secrets"]))
        else:
            out.append(row)
    return out


def _parse_notes(payload: dict) -> list[dict]:
    notes = []
    for raw in payload.get("notes") or []:
        if not isinstance(raw, dict):
            raise EngineError("Refused: a note is an object.")
        extra = sorted(set(raw) - {"slug", "title", "kinds", "sources", "passages", "know", "code"})
        if extra:
            raise EngineError(f"Refused: a note has no field {extra[0]}.")
        slug = str(raw.get("slug") or "")
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            raise EngineError("Refused: a note needs a hyphen-only slug.")
        kinds = raw.get("kinds") or ["document"]
        if not isinstance(kinds, list) or any(kind not in KINDS for kind in kinds):
            raise EngineError("Refused: note kinds are " + ", ".join(KINDS) + ".")
        passages = raw.get("passages")
        if not isinstance(passages, list) or not passages:
            raise EngineError(f"Refused: note {slug} needs at least one passage.")
        notes.append({"slug": slug, "title": _one_line(raw.get("title") or slug, "a title"), "kinds": list(kinds),
                      "sources": [str(item) for item in raw.get("sources") or []], "passages": passages,
                      "know": list(raw.get("know") or []), "code": bool(raw.get("code")), "rows": []})
    return notes


def _code_folders(notes: list[dict], files: list[dict]) -> set[str]:
    """The folders a note owns (a source ending in /) that hold code: the note says `code`, quotes code by path,
    or a code or config file is there."""
    held = set()
    for note in notes:
        quotes_code = note["code"] or any(isinstance(item, dict) and item.get("path") for item in note["passages"])
        for folder in note["sources"]:
            if folder.endswith("/") and (quotes_code or any(
                    row["inside"] and row["kind"] in ("code", "config") and row["path"].startswith(folder)
                    for row in files if not row.get("_folded"))):
                held.add(folder)
    return held


def _assign(notes: list[dict], rows: list[dict]) -> list[dict]:
    if rows and not notes:
        return []
    for row in rows:
        owner = _home(notes, row["source"])[0]
        if owner is not None:
            owner["rows"].append(row)
            if row["outcome"] == "cited" and (row.get("code") or row.get("source_binary")):
                owner["code"] = True
    return notes


def _final_names(notes: list[dict]) -> None:
    """The names the yes writes, numbered on a clash, one counter per note in write order (2.0.0-alpha.17). The
    preview, the manifest, the note's Originals line and the write all use these."""
    for note in notes:
        names: dict[str, int] = {}
        for row in note["rows"]:
            if row["outcome"] == "stored":
                row["final"] = [_flat(row["name"], names)]
            elif row["outcome"] == "converted":
                row["final"] = [_flat(name, names) for name in row["names"]]
                planned = "to " + ", ".join(row["names"])
                if row["note"].startswith(planned):
                    row["note"] = "to " + ", ".join(row["final"]) + row["note"][len(planned):]
            for name in row.get("final") or []:
                if not _copy_name_ok(name):
                    from crav1_2.add_to_sot import copy_name_refusal  # noqa: PLC0415

                    raise EngineError(copy_name_refusal(name))


def _home(notes: list[dict], source: str) -> tuple[dict | None, str | None]:
    """The note that names the source, else the one that owns its folder (longest first) and that folder, else
    the first note."""
    exact = next((note for note in notes if source in note["sources"]), None)
    if exact is not None:
        return exact, None
    folders = [(item, note) for note in notes for item in note["sources"]
               if item.endswith("/") and source.startswith(item)]
    if folders:
        return max(folders, key=lambda pair: len(pair[0]))[::-1]
    return (notes[0] if notes else None), None


def _flags(payload: dict, notes: list[dict], rows: list[dict]) -> list[dict]:
    place = {str(key): value for key, value in (payload.get("place") or {}).items()}
    answers = {str(key): value for key, value in (payload.get("answers") or {}).items()}
    policy = payload.get("policy") or {}
    flags = []

    def add(kind: str, where: str, **extra) -> None:
        number = str(len(flags) + 1)
        recommend = "redact" if kind in ALWAYS_REDACT else {"work": "keep", "private": "redact"}.get(place.get(number))
        answer = answers.get(number)
        if answer is not None and answer not in ANSWERS:
            raise EngineError(f"Refused: answer {number} is {ANSWER_WORDS}.")
        if answer == "leave-out" and not extra.get("source"):
            raise EngineError(f"Refused: item {number} is in a passage, not a file: answer keep or redact.")
        if answer is None and policy.get("mode") == "auto-accept" and recommend:
            answer = recommend
        flags.append({"id": number, "kind": kind, "where": where, "recommend": recommend,
                      "place": place.get(number), "answer": answer, **extra})

    for row in rows:
        if row["outcome"] in ("stored", "converted"):
            texts = [_read_text(path) for path in row.get("texts") or []] or [None]
            for index, text in enumerate(texts):
                finds = people_finds(text) if text is not None else row["people"]
                label = row["source"] if row["inside"] else row["name"]
                if text is not None:
                    label = (row.get("final") or row["names"])[index]
                for item in finds:
                    add(item["kind"], f"{label} L{item['line']}", source=row["source"], line=item["line"],
                        piece=index if text is not None else None)
    for note in notes:
        for number, passage in enumerate(note["passages"], 1):
            for item in people_finds(str((passage or {}).get("quote") or "")):
                add(item["kind"], f"note {note['slug']} passage {number}", note=note["slug"], passage=number)
    for raw in payload.get("flags") or []:
        # What a pattern cannot find (special categories, free text), named by the model.
        add(str(raw.get("kind") or "special-category"), str(raw.get("where") or "?"), source=raw.get("source"),
            find=raw.get("find"))
    return flags


def _decisions(payload: dict, notes: list[dict]) -> tuple[list[dict], list[dict]]:
    slugs = {note["slug"]: note for note in notes}
    out = []
    for raw in payload.get("decisions") or []:
        note = slugs.get(str(raw.get("note")))
        number = raw.get("passage")
        if note is None or type(number) is not int or not 1 <= number <= len(note["passages"]):
            raise EngineError("Refused: a decision names its note slug and passage number.")
        if not str(raw.get("why") or "").strip():
            raise EngineError("Refused: a passage with a pick and no recorded reason is a fact, not a decision.")
        options = list(raw.get("options") or [raw.get("chosen")])
        item = {"note": note["slug"], "passage": number, "question": raw.get("question"), "options": options,
                "chosen": raw.get("chosen"), "why": raw.get("why")}
        if len(options) < 2:
            item["no_alternative"] = event_types.NOT_RECORDED
        if raw.get("original_date"):
            item["original_date"] = raw["original_date"]
        # Shape check now, so the preview never offers a decision the log would refuse.
        trial = {**item, "decision": new_id("decision")}
        trial.pop("note")
        trial.pop("passage")
        event_types.validate("decision.made", trial, _refuse)
        out.append(item)
    kept, conflicts = [], []
    groups: dict[str, list[dict]] = {}
    for item in out:
        groups.setdefault(" ".join(str(item["question"]).split()).casefold(), []).append(item)
    for group in groups.values():
        picks = {str(item["chosen"]).strip().casefold() for item in group}
        dates = [item.get("original_date") for item in group]
        if len(group) > 1 and len(picks) > 1 and (None in dates or len(set(dates)) < len(dates)):
            # No date settles which is newest: a question opens and neither is written.
            conflicts.append({"text": f"Two sources decide \"{group[0]['question']}\" differently. Which one stands?",
                              "where": ", ".join(f"note {item['note']} passage {item['passage']}" for item in group)})
            continue
        group.sort(key=lambda item: item.get("original_date") or "")
        for older, newer in zip(group, group[1:]):
            newer["replaces_plan"] = older
        kept.extend(group)
    return kept, conflicts


def _refuse(message: str) -> None:
    raise EngineError(f"Refused: {message}")


def _one_line(value: object, what: str) -> str:
    text = str(value or "").strip()
    if not text or "\n" in text or "\r" in text:
        raise EngineError(f"Refused: {what} must be one line.")
    return text


# The preview.
def preview_text(plan: dict) -> str:
    lines = ["Starter plan. Nothing is written until you answer and say yes.", ""]
    if not plan["notes"] and not plan["originals"]:
        lines.append("Nothing new since the last run." if plan["rerun"] else "Nothing to write.")
    if plan["originals"] and not plan["notes"]:
        lines.append("No note yet: the starter writes at least one note for what it found. Default outcomes:")
        lines += [f"- {_row_text(row)}" for row in plan["originals"]]
    for note in plan["notes"]:
        code = f", read at commit {plan['commit']}" if note["code"] and plan["commit"] else ""
        lines.append(f"Note {plan['date']}-{note['slug']}: {note['title']}, {len(note['passages'])} passages{code}")
        for row in note["rows"]:
            lines.append(f"- {_row_text(row)}")
    left = [row for row in plan["originals"] if row["outcome"] == "left-out"]
    if left:
        lines += ["", "Left out (name and description only):"]
        lines += [f"- {row['name']}: {row['description']}" for row in left]
    unclear = [row for row in plan["originals"] if row.get("unclear") and not row.get("source_binary")]
    if unclear:
        lines += ["", "Tracked PDF or Office files, listed as documents; say in the yes if one is source, and it is "
                      "cited in place by path, commit and SHA-256 instead:"]
        lines += [f"- {row['source']}" for row in unclear]
    if plan["decisions"]:
        lines += ["", f"Decisions to write ({len(plan['decisions'])}):"]
        for item in plan["decisions"]:
            when = f"decided {item['original_date']}, " if item.get("original_date") else ""
            replaces = " (replaces the older one)" if item.get("replaces_plan") else ""
            lines.append(f"- {item['question']}: {item['chosen']} ({when}note {item['note']} passage "
                         f"{item['passage']}){replaces}")
    if plan["flags"]:
        lines += ["", f"Flagged (answer each by number: {ANSWER_WORDS}):"]
        for flag in plan["flags"]:
            rec = f"Recommended: {flag['recommend']}" if flag["recommend"] else "no recommendation: place it"
            got = f"; answer: {flag['answer']}" if flag["answer"] else ""
            lines.append(f"{flag['id']}. {flag['kind']} at {flag['where']} ({rec}){got}")
    if plan["addresses"]:
        lines += ["", "Check these addresses (kept unless you answer; answer by number in the same reply as the "
                      "yes; the yes adds to the project's lists, the preview never does):"]
        lines += item_lines(plan["addresses"], MAX_LISTED)
    if plan["listed_redact"]["places"]:
        shown = plan["listed_redact"]["places"]
        lines += ["", "Addresses on the redact list, removed: " + ", ".join(shown[:MAX_LISTED])
                  + (f" and {len(shown) - MAX_LISTED} more" if len(shown) > MAX_LISTED else "")]
    if plan["questions"]:
        lines += ["", "Questions to open:"]
        lines += [f"- {item['text']}" + (f" ({item['where']})" if item["where"] else "") for item in plan["questions"]]
    places = plan["secret_places"]["places"]
    if places:
        lines += ["", "Secrets removed, never a choice:"] + [f"- {place}" for place in places[:MAX_LISTED]]
        extra = len(places) - min(len(places), MAX_LISTED) + plan["secret_places"]["more"]
        if extra:
            lines.append(f"... and {extra} more")
    if plan["untracked"]:
        lines += ["", "Untracked files, not stored (add them to git and run again, or name the file in paths):"]
        lines += [f"- {path}" for path in plan["untracked"]]
        if plan["untracked_more"]:
            lines.append(f"... and {plan['untracked_more']} more")
    if plan["skipped"]:
        lines += ["", "Skipped:"] + [f"- {row['path']}: {row['skip']}" for row in plan["skipped"]]
    if plan["duplicates"]:
        lines += ["", "Same bytes, stored once:"] + [f"- {path} = {same}" for path, same in plan["duplicates"]]
    if plan["handed"]:
        lines += ["", "For /crav1-2-add-to-sot (mail, chat, minutes): " + ", ".join(plan["handed"])]
    if plan["unchanged"]:
        lines += ["", f"Unchanged since the last run: {len(plan['unchanged'])} files"]
    if plan["gone"]:
        lines += ["", "Gone since the last run: " + ", ".join(plan["gone"])]
    if plan["position"] and (plan["notes"] or plan["originals"]):
        count = len(plan["position"]["data"]["covered"])
        lines += ["", f"Starting position for /crav1-2-import-source-changes: {count} branch tip"
                      f"{'s' if count != 1 else ''} (scan.done). Later imports start after it."]
    if plan["flags"]:
        policy = plan["policy"] or plan["policy_now"]
        if policy:
            lines += ["", f"Personal-data policy: {policy['types']}; {policy['mode']}; hosted: {policy['hosted']}."]
        else:
            lines += ["", "No personal-data policy in the log yet: ask the one-time questions (types, auto-accept "
                          "or review, where the repo is hosted)."]
        lines += ["", NOT_LEGAL]
    if plan["blockers"]:
        lines += ["", "Before the yes:"]
        lines += [f"- {item} Fix: set git user.name; do not use a speaker label or a placeholder."
                  for item in plan["blockers"]]
    return "\n".join(lines) + "\n"


def _row_text(row: dict) -> str:
    source = row["source"] if row["inside"] else row["name"]
    if row["outcome"] == "stored":
        return f"{source}: stored as {(row.get('final') or [row['name']])[0]}"
    if row["outcome"] == "converted":
        return f"{source}: converted {row['note']}"
    if row["outcome"] == "cited" and row.get("source_binary"):
        return f"{source}: cited in place, {row['note']}, sha256 {row['sha256'][:12]}; source binary, not copied"
    if row["outcome"] == "cited":
        return f"{source}: cited, {row['note']}"
    return f"{source}: left out"


def _public(plan: dict) -> dict:
    """The plan without the temp paths of converted text and without the model's find values."""
    def clean(row: dict) -> dict:
        return {key: value for key, value in row.items() if key not in ("texts", "people", "find", "rows", "_abs")}

    return {"date": plan["date"], "commit": plan["commit"],
            "notes": [{"note": f"{plan['date']}-{note['slug']}", "title": note["title"],
                       "passages": len(note["passages"]), "originals": [clean(row) for row in note["rows"]]}
                      for note in plan["notes"]],
            "flags": [clean(flag) for flag in plan["flags"]],
            "decisions": [{key: value for key, value in item.items() if key != "replaces_plan"}
                          for item in plan["decisions"]],
            "questions": plan["questions"], "unchanged": len(plan["unchanged"]), "gone": plan["gone"],
            "skipped": plan["skipped"], "blockers": plan["blockers"],
            "secrets": plan["secret_places"]["places"],
            "untracked": plan["untracked"], "untracked_more": plan["untracked_more"],
            "addresses": plan["addresses"], "addresses_redacted": plan["listed_redact"]["places"]}


# Two-pass mode.
def _two_pass(repo: Path, payload: dict) -> dict:
    plan = build_plan(repo, payload)
    folder = Path(tempfile.mkdtemp(prefix="crav1-2-starter-"))
    (folder / "plan.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    open_flags = [flag for flag in plan["flags"] if not flag["answer"]]
    lines = ["# Starter questions", "", f"Answer each by number in answers.json: {ANSWER_WORDS}.", ""]
    lines += [f"{flag['id']}. {flag['kind']} at {flag['where']}"
              + (f" (Recommended: {flag['recommend']})" if flag["recommend"] else " (no recommendation: place it)")
              for flag in open_flags] or ["(none)"]
    open_addresses = [item for item in plan["addresses"] if not item["answer"]]
    if open_addresses:
        lines += ["", "Addresses to check, kept when left unanswered: keep once, allow address, allow range, redact.", ""]
        lines += [f"{item['id']}. {item['address']} at {', '.join(item['places'])} (allow range {item['range']})"
                  for item in open_addresses]
    (folder / "questions.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    blank = {flag["id"]: None for flag in open_flags} | {item["id"]: None for item in open_addresses}
    (folder / "answers.json").write_text(json.dumps({"answers": blank}, indent=2) + "\n", encoding="utf-8")
    text = (preview_text(plan) + f"\nPass 1 wrote the plan and {len(open_flags)} questions to {folder}. "
            f"Answer them in answers.json there, then run `python -m crav1_2 starter apply yes from {folder}`.\n")
    return {"wrote": False, "folder": str(folder), "questions": len(open_flags), "text": text}


def _from_folder(folder: Path) -> dict:
    plan_file = folder.expanduser() / "plan.json"
    if not plan_file.is_file():
        raise EngineError(f"Refused: the plan in {folder} is gone. Ask the questions again: "
                          "run `starter apply two-pass`.")
    payload = _payload(json.loads(plan_file.read_text(encoding="utf-8")))
    answers_file = folder.expanduser() / "answers.json"
    if answers_file.is_file():
        given = json.loads(answers_file.read_text(encoding="utf-8")).get("answers") or {}
        payload["answers"] = {**(payload.get("answers") or {}),
                              **{key: value for key, value in given.items() if value is not None}}
    return payload


# The write.
def _write(repo: Path, payload: dict) -> dict:
    from crav1_2.add_to_sot import add_to_sot  # noqa: PLC0415  the existing note write path
    from crav1_2.paths import guarded_write  # noqa: PLC0415
    from crav1_2.repo import append_events, init_repo, read_events, rebuild_views  # noqa: PLC0415
    from crav1_2.fold import fold_events  # noqa: PLC0415

    plan = build_plan(repo, payload)
    if not plan["notes"]:
        if not plan["originals"] and not plan["decisions"]:
            return {"wrote": False, "text": preview_text(plan)}
        raise EngineError("Refused: the starter writes at least one note; add one to the plan.")
    waiting = [flag["id"] for flag in plan["flags"] if not flag["answer"]]
    if waiting:
        raise EngineError(f"Refused: flagged item{'s' if len(waiting) > 1 else ''} {', '.join(waiting)} "
                          "have no answer yet. Answer them, then say yes.")
    if plan["blockers"]:
        raise EngineError("Refused: " + plan["blockers"][0])  # before anything is written, as the preview said
    if not (repo / ".crav1-2" / "engine.json").is_file():
        init_repo(repo)
    hidden = _hidden_values(plan)
    written, checks, note_ids, passages_by_note, sources = [], [], {}, {}, []
    renamed: list[str] = []
    redacted: dict[str, int] = {}
    for note in plan["notes"]:
        originals, manifest = _note_originals(repo, plan, note, hidden, redacted)
        note_payload = {
            "title": note["title"], "date": plan["date"], "slug": note["slug"],
            "extractor": {"passages": [_hide_passage(p, hidden) for p in note["passages"]],
                          "know": [_hide_know(block, hidden) for block in note["know"]]},
            "originals": [{"name": name, "text": text} for name, text, *_rest in originals],
        }
        if note["code"] and plan["commit"]:
            note_payload["read_commit"] = plan["commit"]
        # The plan already applied the address rules to these texts; add-to-sot does not ask again.
        result = add_to_sot(repo, list(note["kinds"]), note_payload, verified=_verified(repo, plan, note),
                            addresses_checked=True)
        note_id = result["note_id"]
        note_ids[note["slug"]] = note_id
        passages_by_note[note["slug"]] = result["events"][0]["data"].get("passage_list") or []
        folder = f"sot/originals/{note_id}"
        guarded_write(repo, f"{folder}/MANIFEST.tsv", _manifest(manifest).encode("utf-8"))
        planned_paths = [f"{folder}/{name}" for name, *_rest in originals]
        if sorted(result.get("paths") or []) != sorted(planned_paths):
            renamed += sorted(set(result.get("paths") or []) ^ set(planned_paths))
        written += planned_paths + [f"{folder}/MANIFEST.tsv"]
        for name, _text, planned, sha, source in originals:
            checks.append((f"{folder}/{name}", planned.encode("utf-8"), sha))
            sources.append((f"{folder}/{name}", source))
    events = _decision_events(plan, note_ids, passages_by_note, fold_events(read_events(repo)))
    events += [_event("question.opened", {"question": new_id("question"), "text": item["text"]})
               for item in plan["questions"]]
    policy = plan["policy"]
    if policy:
        wanted = {key: policy.get(key) for key in ("types", "mode", "hosted")}
        current = fold_events(read_events(repo)).get("policy") or {}
        # The latest policy wins; the same policy again is not a new line.
        if any(current.get(key) != value for key, value in wanted.items()):
            events.append(_event("policy.set", wanted))
    if plan["position"]:
        events.append(plan["position"])
    if events:
        append_events(repo, events)
    rebuild_views(repo)
    if renamed:
        raise EngineError("Refused: the result check found originals whose names differ from the plan: "
                          + ", ".join(renamed))
    problem = _result_problems(repo, checks)
    if problem:
        raise EngineError(problem)
    # The project's lists change last, after every other check passed: a yes that stops leaves them as they were.
    from crav1_2.ip_list import apply_changes  # noqa: PLC0415
    from crav1_2.paths import SETTINGS  # noqa: PLC0415

    added = apply_changes(repo, address_changes(plan["addresses"]))
    return {"wrote": True, "notes": list(note_ids.values()), "paths": written + ([SETTINGS] if added else []),
            "events": len(events), "text": _summary(plan, note_ids, written, redacted, events, sources, added)}


def _verified(repo: Path, plan: dict, note: dict) -> list[int]:
    """The passages the engine finds word for word in their source (2.0.0-alpha.17): a code passage at its
    path and lines, a document passage in one of the note's stored or converted texts. Each becomes a fact. A
    passage that states a decision, an open point or a todo is not a fact, and neither is one no check finds."""
    from crav1_2.starter_check import quotes  # noqa: PLC0415  the same check `starter check` runs

    texts = None
    picks = {item["passage"] for item in plan["decisions"] if item["note"] == note["slug"]}
    out = []
    for index, passage in enumerate(note["passages"]):
        if not isinstance(passage, dict) or index + 1 in picks or passage.get("label") in ("decision", "open", "todo"):
            continue
        quote = str(passage.get("quote") or "")
        if not quote.strip():
            continue
        if passage.get("path"):
            found = not quotes(repo, [{"path": passage["path"], "lines": passage.get("lines"), "quote": quote}])
        else:
            if texts is None:
                texts = [_read_source(row) for row in note["rows"] if row["outcome"] == "stored"]
                texts += [_read_text(path) for row in note["rows"] if row["outcome"] == "converted"
                          for path in row.get("texts") or []]
            found = any(quote in text for text in texts)
        if found:
            out.append(index)
    return out


class _Hidden(dict):
    """Each value to redact (value -> kind), and the address rule: the project's lists and the addresses answered
    redact in this run (2.0.0-alpha.17)."""

    lists: IpLists = IpLists()
    also: frozenset = frozenset()


def _hidden_values(plan: dict) -> _Hidden:
    """Each value to redact, found again from its place (in memory only, never printed)."""
    from crav1_2.starter_scan import people_spans  # noqa: PLC0415

    values = _Hidden()
    values.lists = plan["ip_lists"]
    values.also = frozenset(item["address"] for item in plan["addresses"] if item["answer"] == "redact")
    texts: dict[tuple, str] = {}
    for row in plan["originals"]:
        for index, path in enumerate(row.get("texts") or []):
            texts[(row["source"], index)] = _read_text(path)
        if row["outcome"] == "stored":
            texts[(row["source"], None)] = _read_source(row)
    notes = {note["slug"]: note for note in plan["notes"]}
    for flag in plan["flags"]:
        if flag["answer"] != "redact":
            continue
        if flag.get("find"):
            values[str(flag["find"])] = flag["kind"]
            continue
        if flag.get("note"):
            text = str(notes[flag["note"]]["passages"][flag["passage"] - 1].get("quote") or "")
            line = 1
        else:
            text = texts.get((flag["source"], flag.get("piece")), "")
            line = flag["line"]
        for kind, start, end in people_spans(text):
            if kind == flag["kind"] and text.count("\n", 0, start) + 1 == line:
                values[text[start:end]] = kind
    return values


def _hide(text: str, hidden: dict[str, str]) -> str:
    for value in sorted(hidden, key=len, reverse=True):
        text = text.replace(value, PERSONAL)
    if isinstance(hidden, _Hidden):
        # Whole tokens, prefix length included: a redact-list address, or one answered redact.
        text = redact_addresses(text, hidden.lists, hidden.also)[0]
    return text


def _hide_passage(passage: dict, hidden: dict[str, str]) -> dict:
    return {key: _hide(value, hidden) if isinstance(value, str) else value for key, value in passage.items()}


def _hide_know(block: dict, hidden: dict[str, str]) -> dict:
    return {key: _hide(value, hidden) if isinstance(value, str) else value for key, value in block.items()}


def _read_source(row: dict) -> str:
    """A stored original as text, read from where the scan found it (inside or outside the repo). The bytes are
    decoded as they are (2.0.0-alpha.17): a byte-order mark and CRLF line endings stay."""
    return _read_text(row["_abs"])


def _read_text(path: str | Path) -> str:
    return Path(path).read_bytes().decode("utf-8")


def _note_originals(repo: Path, plan: dict, note: dict, hidden: dict, redacted: dict) -> tuple[list, list]:
    originals, manifest = [], []
    left_by_answer = {flag["source"] for flag in plan["flags"] if flag["answer"] == "leave-out" and flag.get("source")}
    for row in note["rows"]:
        row = dict(row)
        if row["source"] in left_by_answer:
            row.update(outcome="left-out", description=f"a {row['kind']} file left out at your answer")
            _description(row)
        texts = []
        # The final names the preview showed (2.0.0-alpha.17); a left-out file does not renumber the others.
        if row["outcome"] == "stored":
            texts = [(row["final"][0], _read_source(row))]
        elif row["outcome"] == "converted":
            texts = [(name, _read_text(path)) for name, path in zip(row["final"], row["texts"])]
        shown = row["source"] if row["inside"] else row["name"]
        stored = []
        places: dict[str, int] = {}
        for name, text in texts:
            clean = _hide(text, hidden)
            if clean != text:
                redacted["personal data"] = redacted.get("personal data", 0) + 1
                places["personal data"] = places.get("personal data", 0) + clean.count(PERSONAL) - text.count(PERSONAL)
                if name.lower().endswith(".svg") and not _well_formed(clean):
                    row.update(outcome="left-out", description="a diagram that could not be redacted without breaking it")
                    _description(row)
                    stored = []
                    break
            for kind in redact_text(clean)[1]:
                redacted[kind] = redacted.get(kind, 0) + 1
            for item in secret_finds(clean):
                places[item["kind"]] = places.get(item["kind"], 0) + 1
            planned = redact_text(clean)[0]
            # Unredacted, the stored bytes are the source's own; the result check compares them with its SHA-256.
            same = row["outcome"] == "stored" and planned == text
            stored.append((name, clean, planned, row["sha256"] if same else None, shown))
        originals += stored
        if row["outcome"] in ("stored", "converted") and stored:
            row["note"] = row["note"] if row["outcome"] == "converted" else ""
            if places:
                said = "redacted: " + ", ".join(f"{kind} {count}" for kind, count in sorted(
                    places.items(), key=lambda pair: (pair[0] != "personal data", pair[0])))
                row["note"] = f"{row['note']}; {said}" if row["note"] else said
        manifest.append(row)
    return originals, manifest


def _result_problems(repo: Path, checks: list[tuple[str, bytes, str | None]]) -> str | None:
    """Every original re-read (2.0.0-alpha.17): unredacted, its SHA-256 is the source's; redacted, it is the plan's
    text. None when all match, else the refusal naming the cause."""
    import hashlib  # noqa: PLC0415

    source, plan = [], []
    for rel, want, sha in checks:
        data = (repo / rel).read_bytes()
        if sha is not None and hashlib.sha256(data).hexdigest() != sha:
            source.append(rel)
        elif sha is None and data != want:
            plan.append(rel)
    parts = ([f"from its source: {', '.join(source)}"] if source else []) + (
        [f"from the plan: {', '.join(plan)}"] if plan else [])
    return "Refused: the result check found an original that differs " + "; differs ".join(parts) if parts else None


def _well_formed(text: str) -> bool:
    from xml.etree import ElementTree as ET  # noqa: PLC0415

    try:
        ET.fromstring(text)
    except ET.ParseError:
        return False
    return True


def _flat(name: str, names: dict[str, int]) -> str:
    """A flat file name; a second source with the same name gets a numbered prefix."""
    count = names.get(name, 0) + 1
    names[name] = count
    return name if count == 1 else f"{count:02d}-{name}"


def _manifest(rows: list[dict]) -> str:
    lines = ["source\tsha256\toutcome\tnote"]
    for row in rows:
        source = row["source"] if row["inside"] else row["name"]
        note = row.get("note") or ""
        if not row["inside"] and not note.startswith(OUTSIDE):
            note = f"{OUTSIDE}; {note}".rstrip("; ")
        cells = [source, row["sha256"], row["outcome"], note]
        lines.append("\t".join(" ".join(str(cell).split()) for cell in cells))
    return "\n".join(lines) + "\n"


def _event(kind: str, data: dict) -> dict:
    from crav1_2.ulid import ulid  # noqa: PLC0415

    return {"v": 1, "id": ulid(), "at": now_utc(), "by": "engine", "type": kind, "data": data}


def _decision_events(plan: dict, note_ids: dict, passages: dict, state: dict) -> list[dict]:
    """One decision.made per confirmed decision; an older one on the same question is replaced."""
    live = {" ".join(str(rec.get("question")).split()).casefold(): did for did, rec in state["decisions"].items()
            if rec.get("made") and not rec.get("design") and not rec.get("replaced_by")}
    minted: dict[int, str] = {}
    events = []
    for item in plan["decisions"]:
        pid = _passage_id(passages[item["note"]], plan, item)
        data = {key: item[key] for key in ("question", "options", "chosen", "why", "no_alternative", "original_date")
                if key in item}
        data["decision"] = new_id("decision")
        data["source"] = f"{note_ids[item['note']]}#{pid}"
        minted[id(item)] = data["decision"]
        older = minted.get(id(item.get("replaces_plan"))) if item.get("replaces_plan") else None
        older = older or live.get(" ".join(str(item["question"]).split()).casefold())
        if older:
            data["replaces"] = older
        events.append(_event("decision.made", data))
        if older:
            events.append(_event("decision.superseded", {"decision": older, "by": data["decision"]}))
    return events


def _passage_id(written: list[dict], plan: dict, item: dict) -> str:
    note = next(note for note in plan["notes"] if note["slug"] == item["note"])
    quote = str(note["passages"][item["passage"] - 1].get("quote") or "")
    for passage in written:
        if passage.get("quote") == quote or redact_text(quote)[0] == passage.get("quote"):
            return passage["id"]
    if item["passage"] <= len(written):
        return written[item["passage"] - 1]["id"]
    raise EngineError("Refused: a decision's passage was dropped from its note.")


def _summary(plan: dict, note_ids: dict, written: list[str], redacted: dict, events: list[dict],
             stored: list[tuple[str, str]] | None = None, added: list[tuple[str, str]] | None = None) -> str:
    left = [row for row in plan["originals"] if row["outcome"] == "left-out"]
    made = sum(1 for event in events if event["type"] == "decision.made")
    opened = sum(1 for event in events if event["type"] == "question.opened")
    lines = [f"Wrote {len(note_ids)} note{'s' if len(note_ids) != 1 else ''} ({', '.join(note_ids.values())}), "
             f"{len(written)} files under sot/originals/, {made} decision{'s' if made != 1 else ''}."]
    # Each original by its final name and where it came from (2.0.0-alpha.17).
    stored = stored or []
    lines += [f"- {rel} from {source}" for rel, source in stored[:MAX_SUMMARY]]
    if len(stored) > MAX_SUMMARY:
        lines.append(f"... and {len(stored) - MAX_SUMMARY} more")
    lines.append("Result check: every original re-read and matches the plan.")
    sources = sum(1 for row in plan["originals"] if row.get("source_binary") and row["outcome"] == "cited")
    if sources:
        lines.append(f"Source binaries cited in place by path, commit and SHA-256, not copied: {sources}")
    if left:
        lines.append("Left out: " + "; ".join(f"{row['name']} ({row['description']})" for row in left))
    if redacted:
        lines.append("Redacted by kind: " + ", ".join(f"{kind} {count}" for kind, count in sorted(redacted.items())))
    marked = sum(1 for flag in plan["flags"] if flag["answer"] == "not-personal")
    if marked:
        lines.append(f"Marked not personal: {marked}")
    # Addresses (2.0.0-alpha.17): what went to which list, as stored, and how many were kept or redacted.
    from crav1_2.ip_list import added_lines  # noqa: PLC0415

    lines += added_lines(added or [])
    gone = sum(1 for item in plan["addresses"] if item["answer"] == "redact") + plan["listed_redact"]["count"]
    kept = len(plan["addresses"]) - sum(1 for item in plan["addresses"] if item["answer"] == "redact")
    if kept or gone:
        lines.append(f"Addresses checked: {kept} kept, {gone} redacted.")
    lines.append(f"Questions opened: {opened}")
    if any(event["type"] == "scan.done" for event in events):
        lines.append("Starting position recorded for /crav1-2-import-source-changes.")
    lines.append("Nothing is committed.")
    return "\n".join(lines) + "\n"
