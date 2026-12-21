"""Clickable citations in the SoT pages (2.0.0-alpha.19).

A cited passage renders as a Markdown link when one can be formed, else as plain text:

1. a repo with a web URL and a commit: a permalink to that commit, by the host table below (an unknown host gets
   plain ``path:L10-L14``);
2. a repo with no URL or no commit: a link relative to the file being rendered, ``<location>/<path>#L10``;
3. a stored document: a relative link to the stored copy and its line;
4. otherwise plain ``<repo>:<path>:L10-L14``.

Pure: the caller loads the client repo record once (``repos.for_views``) and passes the entries. Nothing here reads a
file or the network, and a missing or invalid record gives plain text, never an error. A passage written before
2.0.0-alpha.19 (no repo, no copy) has no citation here and renders as it always did.
"""

from __future__ import annotations

import posixpath
import re

# Host table: the hostname test and the permalink form.
HOSTS = (
    (lambda host: host == "github.com", "github"),
    (lambda host: host == "gitlab.com", "gitlab"),
    (lambda host: host == "dev.azure.com" or host.endswith(".visualstudio.com"), "azure"),
    (lambda host: host == "bitbucket.org", "bitbucket"),
)
_LINES = re.compile(r"^L(\d+)(?:-L(\d+))?$")


def web_url(url: str | None) -> str | None:
    """The web address of a remote: an https form as it is, an ssh or scp-like form converted, ``.git`` and any
    user dropped. None when it is not a remote a browser can open."""
    if not url:
        return None
    url = url.strip()
    match = (re.match(r"^https?://(?:[^@/]+@)?([^/]+)/(.+)$", url)
             or re.match(r"^ssh://(?:[^@/]+@)?([^/:]+)(?::\d+)?/(.+)$", url)
             or re.match(r"^(?:[^@/:]+@)?([^/:]+):(?!//)(.+)$", url))
    if not match:
        return None
    host, path = match.group(1).lower(), re.sub(r"\.git$", "", match.group(2).strip("/"))
    if host == "ssh.dev.azure.com" and path.startswith("v3/"):
        org, project, name = (path[3:].split("/") + ["", "", ""])[:3]
        return f"https://dev.azure.com/{org}/{project}/_git/{name}"
    if host == "vs-ssh.visualstudio.com" and path.startswith("v3/"):
        org, project, name = (path[3:].split("/") + ["", "", ""])[:3]
        return f"https://{org}.visualstudio.com/{project}/_git/{name}"
    return f"https://{host}/{path}"


def _span(lines: str | None) -> tuple[int, int] | None:
    match = _LINES.fullmatch(str(lines or ""))
    if not match:
        return None
    start = int(match.group(1))
    return start, int(match.group(2) or start)


def permalink(url: str | None, commit: str, path: str, lines: str | None) -> str | None:
    """A link to ``path`` at ``commit`` with a line anchor, or None for a host the table does not know."""
    web = web_url(url)
    if not web or not commit:
        return None
    host = web.split("/")[2]
    kind = next((name for test, name in HOSTS if test(host)), None)
    span = _span(lines)
    if kind == "github":
        anchor = "" if span is None else f"#L{span[0]}" + (f"-L{span[1]}" if span[1] != span[0] else "")
        return f"{web}/blob/{commit}/{path}{anchor}"
    if kind == "gitlab":
        anchor = "" if span is None else f"#L{span[0]}" + (f"-{span[1]}" if span[1] != span[0] else "")
        return f"{web}/-/blob/{commit}/{path}{anchor}"
    if kind == "azure":
        anchor = "" if span is None else (f"&line={span[0]}&lineEnd={span[1] + 1}"
                                          "&lineStartColumn=1&lineEndColumn=1")
        return f"{web}?path=/{path}&version=GC{commit}{anchor}"
    if kind == "bitbucket":
        anchor = "" if span is None else f"#lines-{span[0]}" + (f":{span[1]}" if span[1] != span[0] else "")
        return f"{web}/src/{commit}/{path}{anchor}"
    return None


def _label(path: str, lines: str | None) -> str:
    return f"{path}:{lines}" if lines else path


def _relative(target: str, from_dir: str, lines: str | None) -> str:
    span = _span(lines)
    return posixpath.relpath(target, from_dir) + (f"#L{span[0]}" if span else "")


def cite(passage: dict, repos: list[dict] | None, from_dir: str) -> str | None:
    """The citation of one passage as Markdown, or None when it has none (a passage from before 2.0.0-alpha.19).
    ``from_dir`` is the folder of the file being rendered, relative to the project root (``names.SOT_DIR``
    for the facts page)."""
    if passage.get("copy"):
        lines = passage.get("copy_lines")
        name = passage["copy"].rsplit("/", 1)[-1]
        return f"[{_label(name, lines)}]({_relative(passage['copy'], from_dir, lines)})"
    if not passage.get("repo") or not passage.get("path"):
        return None
    path, lines = passage["path"], passage.get("lines")
    entry = next((item for item in repos or [] if item.get("repo") == passage["repo"]), None)
    if entry is None:
        return f"{passage['repo']}:{_label(path, lines)}"
    if entry.get("url") and passage.get("commit"):
        link = permalink(entry["url"], passage["commit"], path, lines)
        return f"[{_label(path, lines)}]({link})" if link else _label(path, lines)
    location = str(entry.get("location") or "")
    if location and not location.startswith("/") and not re.match(r"^[A-Za-z]:", location):
        return f"[{_label(path, lines)}]({_relative(posixpath.join(location, path), from_dir, lines)})"
    return f"{passage['repo']}:{_label(path, lines)}"


# An inline Markdown link or image: [text](target) or [text](target "title").
_INLINE = re.compile(r"(!?)\[([^\]\n]*)\]\(\s*<?([^)\s>]*)>?(?:\s+\"[^\"\n]*\")?\s*\)")
_ABSOLUTE = re.compile(r"^(?:[A-Za-z][A-Za-z0-9+.-]*:|//)")


def quote_links(quote: str, passage: dict, repos: list[dict] | None, from_dir: str) -> str:
    """A quote as rendered (2.0.0-alpha.20): a relative Markdown link copied from the source would break under
    the SoT folder, so it points at the same target in the cited repo (a permalink at the commit read, or the repo's
    location), and otherwise becomes its text. An absolute link stays; an image becomes its alt text. The quote
    in the log is never changed."""
    def one(match: re.Match[str]) -> str:
        image, text, target = match.groups()
        if _ABSOLUTE.match(target):
            return match.group(0)
        link = None if image else _source_target(target, passage, repos, from_dir)
        return f"[{text}]({link})" if link else text

    return _INLINE.sub(one, quote)


def _source_target(target: str, passage: dict, repos: list[dict] | None, from_dir: str) -> str | None:
    """Where a relative link in a cited passage's file points, as a link from ``from_dir``, or None."""
    if not passage.get("repo") or not passage.get("path"):
        return None
    entry = next((item for item in repos or [] if item.get("repo") == passage["repo"]), None)
    if entry is None:
        return None
    raw, _hash, fragment = target.partition("#")
    path = posixpath.normpath(posixpath.join(posixpath.dirname(passage["path"]), raw)) if raw else passage["path"]
    if path.startswith("../") or path in ("..", ".") or path.startswith("/"):
        return None
    if entry.get("url") and passage.get("commit"):
        link = permalink(entry["url"], passage["commit"], path, None)
        return link + (f"#{fragment}" if fragment and "#" not in link else "") if link else None
    location = str(entry.get("location") or "")
    if location and not location.startswith("/") and not re.match(r"^[A-Za-z]:", location):
        return posixpath.relpath(posixpath.join(location, path), from_dir) + (f"#{fragment}" if fragment else "")
    return None


def passage_of(state: dict, note_id: str, pid: str) -> dict | None:
    note = (state.get("notes") or {}).get(note_id) or {}
    return next((item for item in note.get("passage_list") or [] if item.get("id") == pid), None)
