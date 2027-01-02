"""Run endings. Run next comes first. At most one Also recorded line. No Next: line."""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.names import CONTENT_ROOT, PROJECT_DIR, SPECS_DIR
from crav1_2.refs import ref, short
from crav1_2.schema import SPEC_SLUG
from crav1_2.words import KIND_WORDS, command, one_x

# The add-to-sot capture word and the 1.x kind word it matches (2.0.0-alpha.27 words). 1.x has no session or
# document word: a session is a chat, a document is a dump.
_ONE_X = {
    "from-mail": "mail",
    "from-chat": "chat",
    "from-meeting": "meeting",
    "add-fact": "fact",
    "from-document": "dump",
    "from-session": "chat",
}
_WORD_OF_KIND = {kind: word for word, kind in KIND_WORDS.items()}
_LIST_CAP = 6


def render_ending(
    specs: list[str],
    note_id: str | None,
    follow: list[str] | None = None,
    note_title: str | None = None,
) -> str:
    if specs:
        slug = specs[0]
        extra = ""
        if len(specs) > 1:
            extra = " Matches on " + ", ".join(specs[1:]) + " stay recorded."
        lines = [
            "Run next:",
            f"The note holds an answer on {slug}.{extra}",
            "",
            "Link the answer into the spec:",
            f"`{command('spec', 'link-notes', slug)}`",
        ]
    elif follow:
        lines = ["Run next:", *follow]
    else:
        lines = ["Run next: nothing needed now."]
    if note_id:
        lines.extend(["", f"Also recorded: note {ref(note_title, note_id)}."])
    text = "\n".join(lines) + "\n"
    _check(text)
    return text


def capture_follow(
    repo: Path,
    *,
    kinds: list[str],
    title: str,
    source: str | None,
    passages: list[dict],
) -> list[str]:
    """The matching 1.x command for this source. Suggest only. The caller does not run it.

    One spec in the project is clear. Otherwise a spec slug that the title, the
    file, or a quote names is clear. Anything else stays ``<spec-slug>`` and a
    short question asks the user to pick.
    """
    word = _one_x_word(kinds)
    slugs = project_specs(repo)
    picked = clear_spec(slugs, title=title, source=source, passages=passages)
    lines = [_command(word, picked, source)]
    if picked is None:
        lines.extend(["", _question(word, slugs)])
    return lines


def project_specs(repo: Path) -> list[str]:
    root = repo / SPECS_DIR
    if not root.is_dir():
        return []
    found = []
    for path in sorted(root.glob("*/spec.md")):
        slug = path.parent.name
        if SPEC_SLUG.fullmatch(slug) and path.is_file():
            found.append(slug)
    return found


def clear_spec(slugs: list[str], *, title: str, source: str | None, passages: list[dict]) -> str | None:
    if len(slugs) == 1:
        return slugs[0]
    if not slugs:
        return None
    quotes = " ".join(str(item.get("quote") or "") for item in passages)
    blob = " ".join(part for part in (title, source or "", quotes) if part)
    hits = [
        slug
        for slug in slugs
        if re.search(rf"(?<![A-Za-z0-9-]){re.escape(slug)}(?![A-Za-z0-9-])", blob)
    ]
    if len(hits) == 1:
        return hits[0]
    return None


def _one_x_word(kinds: list[str]) -> str:
    for kind in kinds:
        mapped = _ONE_X.get(_WORD_OF_KIND.get(kind, ""))
        if mapped:
            return mapped
    return "dump"


def _command(word: str, slug: str | None, source: str | None) -> str:
    """The 2.0 step for the 1.x add-to-spec with this source: link the note into the spec (2.0.0-alpha.27)."""
    return f"`{one_x('crav1-add-to-spec', slug or '<spec-slug>')}`"


def _question(word: str, slugs: list[str]) -> str:
    if slugs and len(slugs) <= _LIST_CAP:
        return f"Which spec should this {word} go into? Pick one: {', '.join(slugs)}."
    return "Which spec should this go into? Name the spec slug in place of <spec-slug>."


def render_settled(recorded: str | None) -> str:
    """The link-to-spec ending. Run next first. At most one Also recorded line."""
    lines = ["Run next: nothing needed now."]
    if recorded:
        lines.extend(["", f"Also recorded: {recorded}."])
    text = "\n".join(lines) + "\n"
    _check(text)
    return text


def render_covered() -> str:
    """Every finder item is covered and there is no card. Same sentence in dry-run."""
    text = "Run next: nothing needed; the spec already covers this note.\n"
    _check(text)
    return text


def render_held(matches: list[dict]) -> str:
    """The note still speaks to an open question that holds a task. Suggest the link. Do not say nothing needed."""
    specs: list[str] = []
    tasks: list[str] = []
    questions: list[str] = []
    for row in matches:
        if row["spec"] not in specs:
            specs.append(row["spec"])
        titles = row.get("task_names") or {}
        for task in row["tasks"]:
            shown_task = short(titles.get(task), task)
            if shown_task not in tasks:
                tasks.append(shown_task)
        if row["question"] not in questions:
            questions.append(row["question"])
    shown = ", ".join(tasks)
    if len(questions) == 1:
        lead = f"The note still has an open question that holds {shown}."
        link = "Link it into the spec:"
    else:
        lead = f"The note still has {len(questions)} open questions that hold {shown}."
        link = "Link them into the spec:"
    lines = ["Run next:", lead, "", link]
    for slug in specs:
        lines.append(f"`{command('spec', 'link-notes', slug)}`")
    text = "\n".join(lines) + "\n"
    _check(text)
    return text


def _check(text: str) -> None:
    if not text.startswith("Run next:"):
        raise EngineError("Refused: the ending must start with Run next.")
    also = 0
    for line in text.splitlines():
        if line.startswith("Next:"):
            raise EngineError("Refused: the ending must not use a Next line.")
        if line.startswith("Also recorded:"):
            also += 1
    if also > 1:
        raise EngineError("Refused: the ending has more than one Also recorded line.")
    named = local_name_problem(text)
    if named:
        raise EngineError(f"Refused: the ending names a local file as {named}; name it as a code span from the "
                          "repo, such as `crav1/specs/<slug>/spec.md` (C005).")


# A local file is named as a code span from its repo (C005): never a file:// address, a link to a local file, or an
# absolute path to a file in the project's kit folders. A slash command (`/crav1-...`) and a web address are not local
# files; a file the user named outside every repo (a handover file in the temp folder, a download to import) has no
# repo to be named from, so its path is shown as given.
_FILE_URL = re.compile(r"file://", re.IGNORECASE)
_LOCAL_LINK = re.compile(r"\]\((?!https?:|mailto:|#)([^)\s]+)\)")
_ABSOLUTE = re.compile(r"(?<![\w.~$:/-])(?:/(?!crav1)[\w.@+-]+/[\w.@+/-]*|[A-Za-z]:[\\/][^\s`]*|\\\\[\w.-]+\\[^\s`]*)")


def _in_project(path: str) -> bool:
    parts = re.split(r"[\\/]+", path)
    return CONTENT_ROOT in parts[1:] or PROJECT_DIR in parts[1:]


def local_name_problem(text: str) -> str | None:
    """How a text names a local file the wrong way: a ``file://`` address, a link, or an absolute path into the
    project's kit folders; None when every such file is a code span from its repo."""
    if _FILE_URL.search(text):
        return "a file:// address"
    if _LOCAL_LINK.search(text):
        return "a link"
    if any(_in_project(match.group(0)) for match in _ABSOLUTE.finditer(text)):
        return "an absolute path"
    return None
