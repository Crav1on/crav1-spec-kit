"""``add-to-sot from-pr <pr>`` (2.0.0-alpha.29): one pull request becomes one note, read-only on the host.

The pull request is read only through ``host_read``'s allow-listed reads: ``gh api graphql`` on GitHub, and
``az devops invoke`` with ``--http-method GET`` on Azure DevOps. Nothing is written to the host.

The note uses the existing kinds (A1 D9: no ``pr`` or ``code-change`` kind): the description becomes
``document`` passages and each comment in the comment threads a ``chat`` passage. The pull request record and
its thread status stay events (``pr.*``) and the ``pr-threads`` read; the note does not carry them. The text
copy beside ``note.md`` is a flat, secret-redacted ``pr-<number>.md``, written through the add-to-sot path.

``from-file <json>`` reads a recorded result instead of the host, as ``pr-threads`` does: ``host``, ``remote``
and, under ``pr``, the raw output of the GitHub graphql read, or for Azure DevOps the pull request under ``pr``
and its threads under ``threads``.
"""

from __future__ import annotations

import re
from pathlib import Path

from crav1_2 import host_read
from crav1_2.errors import EngineError

_OPTIONS = ("dry-run", "verbose", "headless")
_GH_PR = (
    "query($owner: String!, $name: String!, $number: Int!) {"
    " repository(owner: $owner, name: $name) { pullRequest(number: $number) {"
    " number title body url createdAt author { login }"
    " comments(first: 100) { nodes { author { login } body createdAt } }"
    " reviewThreads(first: 100) { nodes { path comments(first: 50) { nodes { author { login } body createdAt } } } }"
    " } } }"
)
MAX_PASSAGES = 500


def from_pr(repo: Path, words: list[str], payload: dict | None) -> dict:
    """Read the pull request, build the capture payload, and run the add-to-sot write path with it."""
    from crav1_2.add_to_sot import add_to_sot  # noqa: PLC0415  the one note write path

    ref, options, from_file = _parse(words)
    payload = dict(payload or {})
    extra = set(payload) - {"title", "slug", "added_by", "at"}
    if extra:
        raise EngineError(f"Refused: from-pr has no field {sorted(extra)[0]}. Fields: title, slug, added_by, at.")
    pr = read_pr(repo, ref, from_file)
    capture, kinds = capture_payload(pr)
    capture.update(payload)
    result = add_to_sot(repo, kinds + options, capture)
    result["pr"] = {key: pr[key] for key in ("host", "number", "url") if pr.get(key)}
    result["threads"] = len(pr["threads"])
    return result


def _parse(words: list[str]) -> tuple[str, list[str], str | None]:
    rest = [word for word in words if word != "from-pr"]
    from_file = None
    if "from-file" in rest:
        at = rest.index("from-file")
        if at + 1 >= len(rest):
            raise EngineError("Refused: from-file takes a JSON file, as in `add-to-sot from-pr 41 from-file pr.json`.")
        from_file = rest[at + 1]
        del rest[at:at + 2]
    options = [word for word in rest if word in _OPTIONS]
    refs = [word for word in rest if word not in _OPTIONS]
    if len(refs) != 1:
        raise EngineError("Refused: from-pr takes one pull request: its number or its URL. Words: dry-run, verbose, "
                          "headless, from-file <json>.")
    return refs[0], options, from_file


def read_pr(repo: Path, ref: str, from_file: str | None = None) -> dict:
    """The pull request as host, number, url, title, author, created, description and threads (each a list of
    comments: who, when, body). Read-only. A host that cannot be read is refused in plain words."""
    target = _target(ref)
    recorded = host_read._load_recording(repo, from_file) if from_file else None  # noqa: SLF001
    try:
        host, place = host_read._host(repo, target, recorded)  # noqa: SLF001
        if host == "github":
            raw = recorded.get("pr") if recorded is not None else host_read._call(host, _gh_command(place, target), repo)  # noqa: SLF001
            return _github(raw, target)
        if recorded is not None:
            pr_raw, threads_raw = recorded.get("pr"), recorded.get("threads")
        else:
            pr_raw = host_read._call(host, _az_command(place, target), repo)  # noqa: SLF001
            threads_raw = host_read._call(host, host_read.commands("pr-threads", host, place, target)["threads"],  # noqa: SLF001
                                          repo)
        return _azure(pr_raw, threads_raw, target)
    except host_read.Unreadable as exc:
        raise EngineError(f"Refused: the pull request could not be read: {exc}. Nothing was written.") from exc


def _target(ref: str) -> dict:
    number = re.fullmatch(r"#?(\d+)", ref)
    if number:
        return {"pr": int(number.group(1))}
    match = host_read._GITHUB_PR.match(ref) or host_read._AZURE_PR.match(ref)  # noqa: SLF001
    if match:
        return {"pr": int(match.group("n")), "url": ref}
    raise EngineError(f"Refused: {ref} is not a pull request number or URL.")


def _gh_command(place: dict, target: dict) -> list[str]:
    return ["gh", "api", "graphql", "-f", f"query={_GH_PR}", "-F", f"owner={place.get('owner', '')}",
            "-F", f"name={place.get('repo', '')}", "-F", f"number={target['pr']}"]


def _az_command(place: dict, target: dict) -> list[str]:
    route = [f"pullRequestId={target['pr']}"]
    if place.get("project"):
        route.append(f"project={place['project']}")
    if place.get("repo"):
        route.append(f"repositoryId={place['repo']}")
    org = ["--org", f"https://dev.azure.com/{place['org']}"] if place.get("org") else []
    return ["az", "devops", "invoke", "--area", "git", "--resource", "pullRequests", "--route-parameters", *route,
            "--http-method", "GET", "--api-version", "7.1", "--output", "json", *org]


def _github(raw: object, target: dict) -> dict:
    pr = (((raw or {}).get("data") or {}).get("repository") or {}).get("pullRequest") if isinstance(raw, dict) else None
    if not isinstance(pr, dict):
        raise EngineError(f"Refused: GitHub has no pull request {target['pr']} here. Nothing was written.")
    author = _login((pr.get("author") or {}).get("login"))
    threads = []
    conversation = [_comment((row.get("author") or {}).get("login"), row.get("createdAt"), row.get("body"))
                    for row in _nodes(pr.get("comments"))]
    if any(conversation):
        threads.append([item for item in conversation if item])
    for node in _nodes(pr.get("reviewThreads")):
        comments = [_comment((row.get("author") or {}).get("login"), row.get("createdAt"), row.get("body"))
                    for row in _nodes(node.get("comments"))]
        comments = [item for item in comments if item]
        if comments:
            threads.append(comments)
    return {"host": "github", "number": int(pr.get("number") or target["pr"]), "url": pr.get("url") or target.get("url"),
            "title": _one_line(pr.get("title")) or f"Pull request {target['pr']}", "author": author,
            "created": pr.get("createdAt"), "description": str(pr.get("body") or ""), "threads": threads}


def _azure(pr: object, threads_raw: object, target: dict) -> dict:
    if not isinstance(pr, dict) or not pr.get("pullRequestId"):
        raise EngineError(f"Refused: Azure DevOps has no pull request {target['pr']} here. Nothing was written.")
    threads = []
    rows = threads_raw.get("value") if isinstance(threads_raw, dict) else None
    for thread in rows or []:
        if not isinstance(thread, dict):
            continue
        comments = [_comment((row.get("author") or {}).get("displayName"), row.get("publishedDate"), row.get("content"))
                    for row in thread.get("comments") or []
                    if isinstance(row, dict) and row.get("commentType", "text") != "system"]
        comments = [item for item in comments if item]
        if comments:
            threads.append(comments)
    return {"host": "azure", "number": int(pr["pullRequestId"]), "url": target.get("url"),
            "title": _one_line(pr.get("title")) or f"Pull request {target['pr']}",
            "author": _login((pr.get("createdBy") or {}).get("displayName")), "created": pr.get("creationDate"),
            "description": str(pr.get("description") or ""), "threads": threads}


def _nodes(value: object) -> list[dict]:
    rows = (value or {}).get("nodes") if isinstance(value, dict) else None
    return [row for row in rows or [] if isinstance(row, dict)]


def _login(value: object) -> str:
    return _one_line(value) or "an unnamed author"


def _comment(who: object, when: object, body: object) -> dict | None:
    text = _one_line(body)
    if not text:
        return None
    return {"who": _login(who), "when": _when(when), "body": text}


def _one_line(value: object) -> str:
    return " ".join(str(value or "").split())


def _when(value: object) -> str | None:
    """An ISO time from the host as a passage time: ``YYYY-MM-DD HH:MM`` with its zone."""
    match = re.match(r"^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:\d{2})?$", str(value or ""))
    if not match:
        return None
    return f"{match.group(1)} {match.group(2)}{match.group(3) or ''}"


def _paragraphs(text: str) -> list[str]:
    out = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        line = " ".join(block.split())
        if line:
            out.append(line)
    return out


def capture_payload(pr: dict) -> tuple[dict, list[str]]:
    """The add-to-sot payload and its words: document passages from the description, chat passages from the
    comment threads, and the text copy ``pr-<number>.md``."""
    when = _when(pr.get("created"))
    passages = [{"kind": "document", "who": pr["author"], "quote": paragraph, **({"when": when} if when else {})}
                for paragraph in _paragraphs(pr["description"])]
    for thread in pr["threads"]:
        for comment in thread:
            row = {"kind": "chat", "who": comment["who"], "quote": comment["body"]}
            if comment.get("when"):
                row["when"] = comment["when"]
            passages.append(row)
    if not passages:
        raise EngineError(f"Refused: pull request {pr['number']} has no description and no comment to capture. "
                          "Nothing was written.")
    passages = passages[:MAX_PASSAGES]
    kinds = []
    if any(row["kind"] == "document" for row in passages):
        kinds.append("from-document")
    if any(row["kind"] == "chat" for row in passages):
        kinds.append("from-chat")
    from crav1_2.add_to_sot import _slugify  # noqa: PLC0415

    title = f"Pull request {pr['number']}: {pr['title']}"[:200]
    slug = f"pr-{pr['number']}-{_slugify(pr['title'])}"[:60].rstrip("-")
    payload = {"title": title, "slug": slug, "extractor": {"title": title, "passages": passages},
               "originals": [{"name": f"pr-{pr['number']}.md", "text": copy_text(pr)}]}
    if when:
        payload["date"] = when[:10]
    return payload, kinds


def copy_text(pr: dict) -> str:
    """The flat text copy kept beside note.md: the title, the description and the comments, no status."""
    lines = [f"# Pull request {pr['number']}: {pr['title']}", ""]
    if pr.get("url"):
        lines += [pr["url"], ""]
    lines += [f"Opened by {pr['author']}" + (f", {_when(pr.get('created'))}" if _when(pr.get("created")) else ""), "",
              "## Description", "", pr["description"].strip() or "(none)", ""]
    for number, thread in enumerate(pr["threads"], 1):
        lines += [f"## Thread {number}", ""]
        lines += [f"- {item['who']}" + (f", {item['when']}" if item.get("when") else "") + f": {item['body']}"
                  for item in thread]
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"
