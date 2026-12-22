"""``spec from-notes`` (2.0.0-alpha.32, A2 D3, decision N, C011 to C016, C018): captured notes become specs.

Ideas, bundles and existing repos are captured first (add-to-sot). This word turns them into one spec per feature,
each written by one fresh worker. Four steps, one confirm card:

1. ``spec from-notes [<note id> ...|all-unread] [repos <name> ...]`` with no stdin builds one packet: the passages
   of the named notes (or of every note no spec has read) and a short map of each named repo (C016: a repo the
   words do not name is never read). Writes nothing.
2. The same words with ``{"proposal": {...}}`` on stdin check the skill's proposal and show one card for the whole
   bundle (decision 2): each input labelled intent or context, the features with their slugs, v0 or later, the repo
   map, the bulk assumptions, and a question only for a slug marked mushy (C011, C013, C018). Writes nothing.
3. With ``yes``: one worker packet per v0 slug that has no spec yet, kept in one session file, and the bundle's
   system notes page, written once through ``system_notes.write_system_page`` (C014). A later slug is suggested,
   never walked; a mushy slug waits for its answer.
4. ``spec from-notes land <run>`` with ``{"workers": {<slug>: {"sections": {...}, "handover": "..."}}}`` checks
   each worker's five-field handover (``handover.check``) and writes each spec through ``spec_new`` with every line
   linked to its source passages (C015). A bad handover writes nothing for that slug; the others land. A slug that
   already has a spec is skipped, so a rerun is safe. The ending reports what is left.
"""

from __future__ import annotations

import json
from pathlib import Path

from crav1_2 import view_model as vm
from crav1_2 import words as wt
from crav1_2.errors import EngineError
from crav1_2.schema import SPEC_SLUG

USAGE = "spec from-notes [<note id> ...|all-unread] [repos <name> ...] [yes] | spec from-notes land <run>"
LABELS = ("intent", "context")
RELEASES = ("v0", "later")
# Where a feature stands against the named repos (C018): already done, partly there, or not in the code.
CODE = ("done", "partial", "not-in-code")
MAX_SPECS = 12
MAX_ASSUMPTIONS = 20
_REPO_ENTRIES = 40
_README_LINES = 12
_LINE_CAP = 300
FLOW = "from-notes"
LANDSCAPE = "landscape.md"


def _line(value: object, what: str, cap: int = _LINE_CAP) -> str:
    from crav1_2.lines import line_has_mark  # noqa: PLC0415

    if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value or "\x00" in value:
        raise EngineError(f"Refused: {what} is one line of words.")
    text = " ".join(value.split())
    if len(text) > cap:
        raise EngineError(f"Refused: {what} is longer than {cap} characters.")
    if line_has_mark(text) or "<!--" in text:
        raise EngineError(f"Refused: {what} would write a mark or a comment.")
    return text


# 1. The packet ------------------------------------------------------------------------------------------------


def parse_words(words: list[str]) -> tuple[list[str], bool, list[str], bool]:
    """Note ids (or all-unread), repo names after ``repos``, and a final yes."""
    words = list(words)
    yes = bool(words) and words[-1] == "yes"
    if yes:
        words.pop()
    repos: list[str] = []
    if "repos" in words:
        at = words.index("repos")
        repos, words = words[at + 1:], words[:at]
        if not repos:
            raise EngineError(f"Refused: repos takes one or more repo names. Words: `{USAGE}`.")
    all_unread = "all-unread" in words
    notes = [word for word in words if word != "all-unread"]
    if all_unread and notes:
        raise EngineError("Refused: name notes or say all-unread, not both.")
    if not notes and not all_unread and not repos:
        all_unread = True
    if len(set(notes)) != len(notes) or len(set(repos)) != len(repos):
        raise EngineError("Refused: a note or a repo is named twice.")
    return notes, all_unread, repos, yes


def _used(state: dict) -> set[str]:
    """Notes some spec has read (link-notes) or that a spec was written from (a used_by mark)."""
    read = {row["note"] for row in (state.get("reads") or {}).values()}
    marked = {note for note, rows in (state.get("marks") or {}).items()
              if any(row.get("mark") == "used_by" for row in rows)}
    return read | marked


def select_notes(state: dict, notes: list[str], all_unread: bool) -> list[dict]:
    live = {note_id: note for note_id, note in (state.get("notes") or {}).items() if not note.get("missing")}
    if all_unread:
        used = _used(state)
        return [live[note_id] for note_id in sorted(live) if note_id not in used]
    for note_id in notes:
        if note_id not in live:
            raise EngineError(f"Refused: {note_id} is not a note.")
    return [live[note_id] for note_id in notes]


def read_repo(location: Path) -> dict:
    """A short map of one named checkout: its top-level names and the first lines of its README. Reads only."""
    entries, readme = [], []
    if location.is_dir():
        for child in sorted(location.iterdir(), key=lambda path: path.name):
            if child.name.startswith(".") or child.is_symlink():
                continue
            entries.append(child.name + ("/" if child.is_dir() else ""))
            if len(entries) >= _REPO_ENTRIES:
                break
        for name in ("README.md", "readme.md", "README"):
            path = location / name
            if path.is_file() and not path.is_symlink():
                try:
                    text = path.read_text(encoding="utf-8")
                except (OSError, UnicodeError):
                    break
                readme = [" ".join(line.split())[:_LINE_CAP] for line in text.splitlines() if line.strip()]
                readme = readme[:_README_LINES]
                break
    return {"entries": entries, "readme": readme, "found": location.is_dir()}


def named_repos(project: Path, names: list[str]) -> list[dict]:
    """The named repos from the client repo record, each read once. No other checkout is read."""
    from crav1_2 import repos as rp  # noqa: PLC0415

    record = {entry["repo"]: entry for entry in rp.read(project)}
    out = []
    for name in names:
        entry = record.get(name)
        if entry is None:
            known = ", ".join(sorted(record)) or "none yet"
            raise EngineError(f"Refused: {name} is not in the client repo record. Repos: {known}.")
        where = (project / entry["location"]).resolve()
        out.append({"repo": name, "location": entry["location"], **read_repo(where)})
    return out


def _passages(note: dict) -> list[dict]:
    rows = []
    for passage in note.get("passage_list") or []:
        rows.append({key: passage[key] for key in ("id", "who", "label", "quote") if passage.get(key)})
    return rows


def build_packet(project: Path, state: dict, notes: list[str], all_unread: bool, repos: list[str]) -> dict:
    from crav1_2.spec_new import specs_2_0  # noqa: PLC0415

    chosen = select_notes(state, notes, all_unread)
    if not chosen and not repos:
        raise EngineError("Refused: no unread note to start from. Capture the ideas first with "
                          f"`{wt.command('add-to-sot')}`, or name notes.")
    return {"notes": [{"note": note["note"], "title": note.get("title") or note["note"], "passages": _passages(note)}
                      for note in chosen],
            "repos": named_repos(project, repos),
            "specs": specs_2_0(project, state)}


# 2. The proposal and its one card -------------------------------------------------------------------------------


def check_proposal(packet: dict, payload: dict) -> dict:
    """The proposal, checked against the packet: every input labelled once, slugs and sources that exist."""
    if not isinstance(payload, dict) or set(payload) - {"proposal"} or not isinstance(payload.get("proposal"), dict):
        raise EngineError('Refused: from-notes reads {"proposal": {"inputs", "specs", "assumptions"}}.')
    raw = payload["proposal"]
    extra = set(raw) - {"inputs", "specs", "assumptions", "landscape"}
    if extra:
        raise EngineError(f"Refused: unknown proposal field {sorted(extra)[0]}.")
    notes = {note["note"]: note for note in packet["notes"]}
    repos = {repo["repo"]: repo for repo in packet["repos"]}
    passages = {f"{note_id}#{row['id']}": row for note_id, note in notes.items() for row in note["passages"]}
    inputs = raw.get("inputs")
    if not isinstance(inputs, list):
        raise EngineError("Refused: inputs lists each note and repo with its label, intent or context.")
    labelled: dict[str, str] = {}
    for row in inputs:
        if not isinstance(row, dict) or len(set(row) & {"note", "repo"}) != 1 or set(row) - {"note", "repo", "label"}:
            raise EngineError("Refused: an input is {note or repo, label}.")
        key = f"note {row['note']}" if "note" in row else f"repo {row['repo']}"
        if ("note" in row and row["note"] not in notes) or ("repo" in row and row["repo"] not in repos):
            raise EngineError(f"Refused: {key} is not in the packet.")
        if row.get("label") not in LABELS:
            raise EngineError(f"Refused: {key} is labelled intent or context.")
        if key in labelled:
            raise EngineError(f"Refused: {key} is labelled twice.")
        labelled[key] = row["label"]
    missing = [f"note {note}" for note in notes if f"note {note}" not in labelled]
    missing += [f"repo {repo}" for repo in repos if f"repo {repo}" not in labelled]
    if missing:
        raise EngineError(f"Refused: {missing[0]} has no label; label every input intent or context.")
    specs = raw.get("specs")
    if not isinstance(specs, list) or not specs:
        raise EngineError("Refused: specs lists at least one feature.")
    if len(specs) > MAX_SPECS:
        raise EngineError(f"Refused: at most {MAX_SPECS} features in one bundle; move the rest to later notes.")
    out_specs, seen = [], set()
    for number, row in enumerate(specs, 1):
        allowed = {"slug", "title", "sentence", "release", "from", "repos", "code", "question", "answer"}
        if not isinstance(row, dict) or set(row) - allowed:
            raise EngineError(f"Refused: feature {number} is an object with slug, title, sentence, release and from.")
        slug = row.get("slug")
        if not isinstance(slug, str) or not SPEC_SLUG.fullmatch(slug):
            raise EngineError(f"Refused: feature {number} needs a slug: lower-case words joined by -.")
        if slug in seen:
            raise EngineError(f"Refused: {slug} is proposed twice.")
        seen.add(slug)
        release = row.get("release", "v0")
        if release not in RELEASES:
            raise EngineError(f"Refused: {slug} is v0 or later.")
        sources = row.get("from")
        if not passages:
            raise EngineError(f"Refused: {slug} needs a note passage to start from; capture the idea first.")
        if not isinstance(sources, list) or not sources or any(not isinstance(item, str) or item not in passages
                                                                 for item in sources):
            raise EngineError(f"Refused: from on {slug} lists the packet's passages, like {next(iter(passages))}.")
        names = row.get("repos", [])
        if not isinstance(names, list) or any(name not in repos for name in names):
            raise EngineError(f"Refused: repos on {slug} names only the repos in the packet.")
        if "code" in row and (row["code"] not in CODE or not names):
            raise EngineError(f"Refused: code on {slug} is one of {', '.join(CODE)}, with the repos it was matched "
                              "against.")
        item = {"slug": slug, "title": _line(row.get("title") or slug.replace("-", " ").capitalize(), "a title"),
                "sentence": _line(row.get("sentence"), f"the sentence of {slug}"), "release": release,
                "from": list(dict.fromkeys(sources)), "repos": list(names)}
        if "code" in row:
            item["code"] = row["code"]
        if row.get("question") is not None:
            item["question"] = _line(row["question"], f"the question on {slug}")
            if row.get("answer") is not None:
                item["answer"] = _line(row["answer"], f"the answer on {slug}")
        elif row.get("answer") is not None:
            raise EngineError(f"Refused: {slug} has an answer and no question.")
        out_specs.append(item)
    assumptions = raw.get("assumptions", [])
    if not isinstance(assumptions, list) or len(assumptions) > MAX_ASSUMPTIONS:
        raise EngineError(f"Refused: assumptions is a list of at most {MAX_ASSUMPTIONS} lines.")
    return {"inputs": labelled, "specs": out_specs,
            "assumptions": [_line(text, f"assumption {number}") for number, text in enumerate(assumptions, 1)],
            "landscape": _line(raw["landscape"], "the landscape") if raw.get("landscape") else None}


def _sorted_specs(proposal: dict, have: set[str]) -> dict[str, list[dict]]:
    """v0 slugs to walk, slugs that already have a spec, later ones, and mushy ones still waiting for an answer."""
    out: dict[str, list[dict]] = {"walk": [], "have": [], "later": [], "waiting": []}
    for row in proposal["specs"]:
        if row["slug"] in have:
            out["have"].append(row)
        elif row["release"] == "later":
            out["later"].append(row)
        elif row.get("question") and not row.get("answer"):
            out["waiting"].append(row)
        else:
            out["walk"].append(row)
    return out


def card_text(packet: dict, proposal: dict, have: set[str]) -> str:
    groups = _sorted_specs(proposal, have)
    lines = [f"Card: Start {len(groups['walk'])} spec{'s' if len(groups['walk']) != 1 else ''} from "
             f"{len(packet['notes'])} notes and {len(packet['repos'])} repos, one fresh worker each?"]
    lines.append("Inputs:")
    lines += [f"- {key}: {label}" for key, label in proposal["inputs"].items()]
    for name, title in (("walk", "v0, written now"), ("later", "later, suggested only"),
                        ("waiting", "mushy, waiting for your answer"), ("have", "already a spec, skipped")):
        if groups[name]:
            lines.append(f"Features ({title}):")
            for row in groups[name]:
                code = f" · code: {row['code']}" if row.get("code") else ""
                repos = f" · repos: {', '.join(row['repos'])}" if row["repos"] else ""
                lines.append(f"- {row['slug']}: {row['title']}. {row['sentence']} ({len(row['from'])} passages"
                             f"{repos}{code})")
                if row.get("question"):
                    lines.append(f"  Question: {row['question']}" + (f" Answer: {row['answer']}"
                                                                     if row.get("answer") else ""))
    if packet["repos"]:
        lines.append("Repo map:")
        for repo in packet["repos"]:
            users = [row["slug"] for row in proposal["specs"] if repo["repo"] in row["repos"]]
            lines.append(f"- {repo['repo']} ({repo['location']}): {', '.join(users) or 'no feature yet'}")
    if proposal["assumptions"]:
        lines.append("Assumptions:")
        lines += [f"{number}. {text}" for number, text in enumerate(proposal["assumptions"], 1)]
    lines.append("Yes writes one worker packet per v0 spec and the bundle's system notes page; each spec is written "
                 "when its worker returns.")
    return "\n".join(lines) + "\n"


# 3. Yes: the worker packets and the system notes ----------------------------------------------------------------


def worker_packet(packet: dict, proposal: dict, row: dict) -> dict:
    """What one fresh worker gets for one slug: the feature, its passages, its repos and the bulk assumptions."""
    from crav1_2.handover import FIELDS  # noqa: PLC0415
    from crav1_2.spec_new import SECTIONS  # noqa: PLC0415

    passages = []
    for ref in row["from"]:
        note_id, pid = ref.split("#", 1)
        note = next(note for note in packet["notes"] if note["note"] == note_id)
        passage = next(item for item in note["passages"] if item["id"] == pid)
        passages.append({"ref": ref, **{key: passage[key] for key in ("who", "label", "quote") if key in passage}})
    return {"slug": row["slug"], "title": row["title"], "sentence": row["sentence"], "release": row["release"],
            **({"code": row["code"]} if row.get("code") else {}),
            **({"question": row["question"], "answer": row["answer"]} if row.get("answer") else {}),
            "passages": passages,
            "repos": [repo for repo in packet["repos"] if repo["repo"] in row["repos"]],
            "assumptions": proposal["assumptions"],
            "sections": list(SECTIONS),
            "returns": {"sections": "{<section>: [{\"text\": \"<one line>\", \"from\": [\"<ref>\"]}]}",
                        "handover": " ".join(f"{name}:" for name in FIELDS)}}


def landscape_body(run: str, packet: dict, proposal: dict) -> str:
    lines = ["# Landscape", "", f"Written once for the bundle {run} by from-notes. A hand-written Confirmed section "
             "stays as it is.", ""]
    if proposal.get("landscape"):
        lines += [proposal["landscape"], ""]
    lines += ["## Inputs", ""]
    lines += [f"- {key}: {label}" for key, label in proposal["inputs"].items()]
    lines += ["", "## Repos", ""]
    if packet["repos"]:
        lines += ["| Repo | Location | Features |", "| --- | --- | --- |"]
        for repo in packet["repos"]:
            users = ", ".join(row["slug"] for row in proposal["specs"] if repo["repo"] in row["repos"]) or "none"
            lines.append(f"| {repo['repo']} | {repo['location']} | {users} |")
    else:
        lines.append("(none)")
    lines += ["", "## Features", "", "| Feature | Slug | Release | Code |", "| --- | --- | --- | --- |"]
    for row in proposal["specs"]:
        lines.append(f"| {row['title'].replace('|', '/')} | {row['slug']} | {row['release']} | "
                     f"{row.get('code', '')} |")
    lines += ["", "## Assumptions", ""]
    lines += [f"{number}. {text}" for number, text in enumerate(proposal["assumptions"], 1)] or ["(none)"]
    return "\n".join(lines) + "\n"


def _have(project: Path) -> set[str]:
    """Every slug whose spec folder already holds a spec.md (2.0 or 1.x): from-notes never writes over one."""
    from crav1_2.paths import spec_dir  # noqa: PLC0415

    folder = project / spec_dir()
    return {path.name for path in folder.iterdir() if (path / "spec.md").is_file()} if folder.is_dir() else set()


def from_notes_word(project: Path, args: list[str], payload: dict | None) -> dict:
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.repo import read_events, require_init  # noqa: PLC0415

    if args[:1] == ["land"]:
        return land(project, args[1:], payload)
    notes, all_unread, repos, yes = parse_words(args)
    require_init(project)
    state = fold_events(read_events(project))
    packet = build_packet(project, state, notes, all_unread, repos)
    words = [*(["all-unread"] if all_unread else notes), *(["repos", *repos] if repos else [])]
    if not payload:
        if yes:
            raise EngineError("Refused: yes takes the proposal on stdin; send the card's proposal again.")
        return {"wrote": False, "packet": packet,
                "text": f"Packet: {len(packet['notes'])} notes and {len(packet['repos'])} repos. Wrote nothing.\n",
                "ending": wt.run_next("Propose the features from this packet, then show the one card:", "spec",
                                      "from-notes", *words)}
    proposal = check_proposal(packet, payload)
    have = _have(project)
    card = card_text(packet, proposal, have)
    if not yes:
        return {"wrote": False, "proposal": proposal, "card_text": card, "text": "Wrote nothing.\n",
                "ending": wt.run_next("Say yes to this card; the skill adds yes to the same words:", "spec",
                                      "from-notes", *words)}
    return _start(project, state, packet, proposal, have)


def _start(project: Path, state: dict, packet: dict, proposal: dict, have: set[str]) -> dict:
    from crav1_2.add_to_sot import next_run  # noqa: PLC0415
    from crav1_2.repo import read_events  # noqa: PLC0415
    from crav1_2.sessions import write_session  # noqa: PLC0415
    from crav1_2.paths import system_rel  # noqa: PLC0415
    from crav1_2.system_notes import write_system_page  # noqa: PLC0415

    groups = _sorted_specs(proposal, have)
    run = next_run(project, read_events(project))
    packets = {row["slug"]: worker_packet(packet, proposal, row) for row in groups["walk"]}
    write_session(project, run, "open" if packets else "ended", step="workers",
                  left=list(packets), payload={"flow": FLOW, "proposal": proposal, "packets": packets,
                                               "landed": [], "skipped": {}})
    page = write_system_page(project, system_rel(LANDSCAPE), landscape_body(run, packet, proposal))
    left = _left_lines(groups, {}, list(packets))
    text = (f"Wrote {len(packets)} worker packet{'s' if len(packets) != 1 else ''} in run {run} and {page}.\n"
            + left)
    ending = (wt.run_next("Launch one fresh worker per spec with its packet, then land what they return:", "spec",
                          "from-notes", "land", run) if packets
              else wt.run_next("Nothing to write now. See the feature list:", "what-do-we-know", "show-sot"))
    return {"wrote": True, "run": run, "packets": packets, "system_page": page, "text": text, "ending": ending,
            "later": [row["slug"] for row in groups["later"]], "waiting": [row["slug"] for row in groups["waiting"]],
            "skipped": [row["slug"] for row in groups["have"]]}


def _left_lines(groups: dict, skipped: dict[str, str], pending: list[str]) -> str:
    lines = []
    if pending:
        lines.append(f"Waiting for workers: {', '.join(pending)}.")
    if groups.get("later"):
        lines.append(f"Suggested for later, not walked: {', '.join(row['slug'] for row in groups['later'])}.")
    if groups.get("waiting"):
        lines.append("Waiting for an answer: " + "; ".join(f"{row['slug']} ({row['question']})"
                                                         for row in groups["waiting"]) + ".")
    if groups.get("have"):
        lines.append(f"Already a spec, skipped: {', '.join(row['slug'] for row in groups['have'])}.")
    for slug, why in skipped.items():
        lines.append(f"Not written: {slug}: {why}")
    return "".join(line + "\n" for line in lines)


# 4. Land: each worker's sections and handover --------------------------------------------------------------------


def _load(project: Path, run: str) -> dict:
    from crav1_2.paths import PROJECT_DIR  # noqa: PLC0415
    from crav1_2.schema import RUN_ID  # noqa: PLC0415

    if not RUN_ID.fullmatch(run or ""):
        raise EngineError(f"Refused: land takes the run, like s-0001. Words: `{USAGE}`.")
    path = project / PROJECT_DIR / "sessions" / f"{run}.json"
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise EngineError(f"Refused: there is no from-notes run {run}.") from exc
    if (body.get("payload") or {}).get("flow") != FLOW:
        raise EngineError(f"Refused: {run} is not a from-notes run.")
    return body


def _sections(packet: dict, raw: object) -> tuple[dict, list[tuple[str, str]]]:
    """A worker's sections, as spec_new renders them: each line's sources index the refs list."""
    from crav1_2.spec_new import SECTIONS  # noqa: PLC0415

    allowed = [row["ref"] for row in packet["passages"]]
    if not isinstance(raw, dict) or not raw:
        raise EngineError("the sections are an object of section name to lines.")
    refs: list[tuple[str, str]] = []
    index: dict[str, int] = {}
    filled: dict[str, list[tuple[str, list[int]]]] = {}
    for name, lines in raw.items():
        if name not in SECTIONS:
            raise EngineError(f"the spec has no section {name}.")
        if not isinstance(lines, list):
            raise EngineError(f"{name} takes a list of lines.")
        for row in lines:
            if not isinstance(row, dict) or set(row) - {"text", "from"}:
                raise EngineError(f"a line under {name} is an object with text and from.")
            text = _line(row.get("text"), f"a line under {name}")
            if text.startswith(("#", "Status:")):
                raise EngineError(f"a line under {name} cannot be a heading or a status line.")
            sources = row.get("from")
            if not isinstance(sources, list) or not sources or any(item not in allowed for item in sources):
                raise EngineError(f"a line under {name} links only to its packet's passages.")
            numbers = []
            for ref in dict.fromkeys(sources):
                if ref not in index:
                    index[ref] = len(refs)
                    refs.append(tuple(ref.split("#", 1)))
                numbers.append(index[ref])
            filled.setdefault(name, []).append((text, numbers))
    if "Problem" not in filled:
        first = allowed[0]
        if first not in index:
            index[first] = len(refs)
            refs.append(tuple(first.split("#", 1)))
        filled["Problem"] = [(packet["sentence"], [index[first]])]
    return filled, refs


def _write_spec(project: Path, packet: dict, worker: object) -> list[str]:
    """Check one worker's return and write its spec. Raises EngineError with the reason; writes nothing then."""
    from crav1_2.fold import fold_events  # noqa: PLC0415
    from crav1_2.handover import check  # noqa: PLC0415
    from crav1_2.ids import new_id  # noqa: PLC0415
    from crav1_2.paths import guarded_spec_create, spec_create_problem  # noqa: PLC0415
    from crav1_2.repo import append_events, read_events  # noqa: PLC0415
    from crav1_2.schema import now_utc  # noqa: PLC0415
    from crav1_2.spec_new import render_spec  # noqa: PLC0415
    from crav1_2.ulid import ulid  # noqa: PLC0415

    if not isinstance(worker, dict) or set(worker) - {"sections", "handover"}:
        raise EngineError("the worker returns sections and a handover.")
    handover = check(worker.get("handover"))  # refuses a bad five-field block before anything is written
    filled, refs = _sections(packet, worker.get("sections"))
    slug = packet["slug"]
    text = render_spec({"slug": slug, "title": packet["title"], "sections": filled}, None, None, refs=refs)
    problem = spec_create_problem(project, slug, text)
    if problem:
        raise EngineError(problem.removeprefix("Refused: "))
    state = fold_events(read_events(project))
    events = []

    def event(kind: str, data: dict) -> dict:
        return {"v": 1, "id": ulid(), "at": now_utc(), "by": "engine", "type": kind, "data": data}

    if slug not in vm.slices_by_slug(state):
        events.append(event("slice.created", {"slice": new_id("slice"), "slug": slug, "label": packet["title"]}))
    for note_id in dict.fromkeys(note for note, _pid in refs):
        events.append(event("note.marked", {"note": note_id, "mark": "used_by", "value": f"spec {slug}"}))
    append_events(project, events)
    guarded_spec_create(project, slug, text)
    return handover.split("\n")


def land(project: Path, args: list[str], payload: dict | None) -> dict:
    from crav1_2.repo import rebuild_views, require_init  # noqa: PLC0415
    from crav1_2.sessions import write_session  # noqa: PLC0415

    if len(args) != 1:
        raise EngineError(f"Refused: land takes the run. Words: `{USAGE}`.")
    require_init(project)
    session = _load(project, args[0])
    body = session["payload"]
    if not isinstance(payload, dict) or set(payload) != {"workers"} or not isinstance(payload["workers"], dict):
        raise EngineError('Refused: land reads {"workers": {<slug>: {"sections": {...}, "handover": "..."}}}.')
    workers = payload["workers"]
    unknown = sorted(set(workers) - set(body["packets"]))
    if unknown:
        raise EngineError(f"Refused: {unknown[0]} has no worker packet in {args[0]}.")
    have = _have(project)
    landed, skipped, pending = list(body.get("landed") or []), {}, []
    for slug, packet in body["packets"].items():
        if slug in landed:
            continue
        if slug in have:
            skipped[slug] = "it already has a spec; nothing was written."
            continue
        if slug not in workers:
            pending.append(slug)
            continue
        try:
            _write_spec(project, packet, workers[slug])
        except EngineError as exc:
            skipped[slug] = (exc.message if hasattr(exc, "message") else str(exc)).removeprefix("Refused: ")
            pending.append(slug)
            continue
        landed.append(slug)
    write_session(project, args[0], "open" if pending else "ended", step="workers", left=pending,
                  payload={**body, "landed": landed, "skipped": {**(body.get("skipped") or {}), **skipped}})
    if landed:
        rebuild_views(project)
    now = [slug for slug in landed if slug not in (body.get("landed") or [])]
    text = (f"{wt.REMINDER}\n" if now else "") + (
        f"Wrote {len(now)} spec{'s' if len(now) != 1 else ''}: {', '.join(now) or 'none'}.\n")
    proposal = body.get("proposal") or {}
    groups = {"later": [row for row in proposal.get("specs", []) if row.get("release") == "later"],
              "waiting": [row for row in proposal.get("specs", []) if row.get("release") == "v0"
                          and row.get("question") and not row.get("answer")]}
    text += _left_lines(groups, skipped, [slug for slug in pending if slug not in skipped])
    if pending:
        ending = wt.run_next("Some specs are not written yet. Rerun their workers, then land them:", "spec",
                             "from-notes", "land", args[0])
    elif now:
        ending = wt.run_next("The specs are written. See which tasks of the first one are ready:", "walk",
                             "ready-check", now[0])
    else:
        ending = wt.run_next("Nothing was left to write. See the feature list:", "what-do-we-know", "show-sot")
    return {"wrote": bool(now), "run": args[0], "landed": now, "skipped": skipped, "pending": pending,
            "text": text, "ending": ending}
