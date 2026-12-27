"""The review record, the draft, posting, and re-review (2.0.0-alpha.24; C113, C114, C115).

- ``review draft <pr> findings-file <path> [kind re-review]`` (read-only): checks the findings file (outside the
  repository, at most 120 lines; one finding per line, ``blocker:``, ``bug:``, ``test:`` or ``question:``, then
  an optional ``<path>:<line>`` and the text; ``opening:`` sets the opening line) and prints the paste-ready
  review block: Blockers, Bugs, Tests to add, Questions, each item two lines with a link to the file and line on
  the head commit where the host's link form is known. A blocker or a bug is **Changes needed**; only tests or a
  question is **Approve with comments**; nothing is **Approve** with one plain line. First person, no praise, no
  table; the block never names the kit or a lane. A re-review starts ``Re-review at <sha>`` with ``Since last time``.
- ``review record <pr>`` (read-only): every ``review.posted`` for the pull request, newest last.
- ``review post <pr> body-file <path> [verdict <v>] [kind review|re-review] [head <sha>] [yes]``: without yes the
  exact text and the vote, nothing posted; with yes one comment through ``host_write.post_comment`` (the vote follows
  the verdict, never reject; your own pull request on GitHub is a plain comment, and said so), the posted text compared
  with the draft when the host returns it, then one ``review.posted``. The block, and the posted text the host
  returns, pass the personal-data and secrets check first (2.0.0-alpha.49, C031): secrets removed and named by kind. A failed post appends nothing and is not
  retried by another route.
- ``review posted <pr> verdict <v> [kind review|re-review] [head <sha>] [yes]``: records a review posted by hand.
  Nothing is sent to the host.
- ``rereview_plan`` is what ``review pick`` prints when the last review was by the same reviewer: the commits and
  files since that head, read only these; else a full review with the reason.

The recorded head is the head read (2.0.0-alpha.39): the head on disk that the draft was made from, never the host's.
When the host's head moved since the read (it is not the head on disk, or ``head <sha>`` from the draft is not the
head on disk), the post is refused with one line naming re-review, and nothing is posted or recorded.

A thread reply is not a review (2.0.0-alpha.39): ``review.posted`` takes kind review or re-review only, and every
reader that counts reviews counts only these two.
"""

from __future__ import annotations

import difflib
import re
from pathlib import Path

from crav1_2 import host_read, host_write
from crav1_2 import review as rv
from crav1_2 import ship_git as sg
from crav1_2 import words as wt
from crav1_2.errors import EngineError
from crav1_2.event_types import REVIEW_KINDS, VERDICTS
from crav1_2.ids import new_id
from crav1_2.redact import check_lines

MAX_LINES = 120
SECTIONS = (("blocker", "Blockers"), ("bug", "Bugs"), ("test", "Tests to add"), ("question", "Questions"))
VERDICT_TEXT = {"changes-needed": "Changes needed", "approve-with-comments": "Approve with comments",
                "approve": "Approve"}
VOTE = {"changes-needed": "request-changes", "approve-with-comments": "comment", "approve": "approve"}
_LINE = re.compile(r"^(blocker|bug|test|question)\s*:\s*(?:(\S+?):(\d+)\s+)?(.+)$", re.I)
_VERDICT_LINE = re.compile(r"^Verdict:\s*(Changes needed|Approve with comments|Approve)\s*$", re.M)


# The shared posted-text check (2.0.0-alpha.28) --------------------------------------------------------
# Everything written outside the kit (a pull request title and body, a release body, a review, a reply) is plain:
# it says "feature", and names no kit word, task handle, kit id or kit path. One check for every outside write.

# Command words of the table that are plain English compounds, so they stay allowed in outside text.
PLAIN_COMPOUNDS = ("catch-up", "go-ahead", "tidy-up", "current-status", "look-up")
# Kit words that are not ordinary English. Single-word skill names (build, design, review...) are ordinary English
# and stay allowed; a skill command (with its prefix) never is.
KIT_TERMS = ("spec", "specs", "SoT", "Source of Truth", "handover", "handovers", "slice", "slices")
_HANDLE = re.compile(r"(?<![\w/#-])T\d{1,4}(?![\w-])")
_KIT_ID = re.compile(r"\b(?:task|slice|branch|pr|claim|note|todo|design|question|decision|approval|stage|copy)_"
                     r"[0-9A-Za-z]+\b|\b(?:finding|review|nomination|suggestion|asked)_[0-7][0-9A-HJKMNP-TV-Z]{25}\b")
# 2.0.0-alpha.39: the kit's other handles (FN-1JA6, NM-..., RV-...), and the security line, which is kit bookkeeping.
_KIT_HANDLE = re.compile(r"(?<![\w-])(?:FN|NM|RV|SG|AQ|CL|TD|DS|AP)-[0-9A-HJKMNP-TV-Z]{4}(?![\w-])")
_SECURITY_LINE = re.compile(r"^\s*Security \(shown here only, never posted\)", re.I)


def _kit_words() -> list[str]:
    from crav1_2 import words as wt  # noqa: PLC0415

    found = [row.word for row in wt.WORDS if row.word not in PLAIN_COMPOUNDS]
    found += [name for name in wt.SKILL_NAMES if "-" in name and name not in PLAIN_COMPOUNDS]
    return sorted(set(found), key=lambda word: (-len(word), word))


def _kit_paths() -> list[str]:
    from crav1_2 import names  # noqa: PLC0415

    return sorted({f"{names.PROJECT_DIR}/", f"{names.NEW_PROJECT_DIR}/", f"{names.SOT_DIR}/", f"{names.VIEWS_DIR}/",
                   f"{names.SPECS_DIR}/", f"{names.DESIGN_DIR}/", names.SKILL_PREFIX, "/" + names.NEW_SKILL_PREFIX},
                  key=lambda path: (-len(path), path))


def plain_problems(text: str) -> list[str]:
    """Each kit word, task handle, kit id or kit path in outside text, one line each: ``line <n>: <what> <found>``."""
    problems = []
    terms = [re.compile(rf"(?<![\w-]){re.escape(term)}(?![\w-])", 0 if term[0].isupper() else re.I)
             for term in KIT_TERMS]
    words = [re.compile(rf"(?<![\w/-]){re.escape(word)}(?![\w-])", re.I) for word in _kit_words()]
    paths = _kit_paths()
    for number, line in enumerate(str(text).split("\n"), 1):
        hits = []
        hits += [f"kit path {path}" for path in paths if path in line]
        hits += [f"kit id {match.group(0)}" for match in _KIT_ID.finditer(line)]
        hits += [f"task handle {match.group(0)}" for match in _HANDLE.finditer(line)]
        hits += [f"kit handle {match.group(0)}" for match in _KIT_HANDLE.finditer(line)]
        if _SECURITY_LINE.search(line):
            hits.append("kit bookkeeping (the security line)")
        hits += [f"kit word {match.group(0)}" for pattern in terms + words for match in pattern.finditer(line)]
        seen = []
        for hit in hits:
            if hit not in seen:
                seen.append(hit)
        problems += [f"line {number}: {hit}" for hit in seen]
    return problems


_FEATURE = re.compile(r"(?<![\w-])features?(?![\w-])", re.I)


def feature_problems(text: str, capability: str | None = None) -> list[str]:
    """The positive check (2.0.0-alpha.42): outside text that names the capability says "feature" where it does.

    The text says feature at least once; with ``capability`` (its name, such as a feature's title), the first line
    that names it says feature too, and so does every heading that names it."""
    lines = str(text).split("\n")
    problems = []
    if not any(_FEATURE.search(line) for line in lines):
        problems.append("line 1: says no feature: name the capability the product gains as a feature")
    name = " ".join(str(capability or "").split()).lower()
    if name:
        first = True
        for number, line in enumerate(lines, 1):
            if name not in " ".join(line.split()).lower():
                continue
            if (first or line.lstrip().startswith("#")) and not _FEATURE.search(line):
                problems.append(f"line {number}: names {capability} without saying feature")
            first = False
    return problems


def check_plain(text: str, what: str, *, feature: str | bool | None = None) -> None:
    """Refuse outside text that is not plain. ``what`` names it in the refusal (the pull request body...).

    ``feature`` (2.0.0-alpha.42) adds the positive check: True, the text says feature; a name, it says feature
    where it names that capability too."""
    problems = plain_problems(text)
    if feature:
        problems += feature_problems(text, feature if isinstance(feature, str) else None)
    if problems:
        raise EngineError(f"Refused: {what} is written outside the kit and must be plain: it says feature and names no "
                          "kit word, task handle, kit id or kit path. Found:\n" + "\n".join(f"- {line}" for line in
                                                                                           problems[:20])
                          + "\nReword those lines, then run the same words again. Nothing was posted.")


def _data_checked(project: Path, text: str) -> tuple[str, list[dict]]:
    """The shared personal-data and secrets check on outside text (2.0.0-alpha.49, C031): ``redact.data_check``
    under the project's data policy. Secrets are always removed; finds come by kind and line, never the value."""
    from crav1_2.redact import data_check  # noqa: PLC0415
    from crav1_2.settings import data_policy_on  # noqa: PLC0415

    return data_check(text, data_policy_on(project))


def plain_word(text: str, feature: str | bool | None = None) -> dict:
    """``review plain [feature [<name>]]`` (2.0.0-alpha.28): the shared check on text read from stdin. Reads only.
    ``feature`` (2.0.0-alpha.42) adds the positive check that the text says feature where it names the capability."""
    check_plain(text, "this text", feature=feature)
    said = " It says feature where it names the capability." if feature else ""
    return {"wrote": False, "ok": True, "lines": len(text.split("\n")),
            "text": f"Plain: no kit word, task handle, kit id or kit path.{said} It can be posted outside the kit.\n"}


def post_words(project: Path, word: str, number: int, name: str | None, rest: list[str], yes: bool) -> dict:
    handler = {"draft": draft_word, "record": record_word, "post": post_word, "posted": posted_word,
               "findings": findings_word}[word]
    return handler(project, number, name, rest, yes)


def _keys(rest: list[str], allowed: tuple[str, ...], flags: tuple[str, ...] = ()) -> dict:
    out, words = {}, list(rest)
    while words:
        word = words.pop(0)
        if word in flags:
            out[word] = True
        elif word in allowed and words and word not in out:
            out[word] = words.pop(0)
        else:
            raise EngineError(f"Refused: the words take {', '.join(allowed + flags) or 'nothing more'}. Got {word}.")
    return out


def _outside(project: Path, root: Path, raw: str, what: str) -> str:
    """The text of a file outside every repository here (it is never committed)."""
    path = Path(raw).expanduser()
    path = path if path.is_absolute() else Path.cwd() / path
    if not path.is_file():
        raise EngineError(f"Refused: {raw} is not a file.")
    tops = {Path(project).resolve(), Path(root).resolve()}
    kit_top = sg.out(project, "rev-parse", "--show-toplevel")
    if kit_top:
        tops.add(Path(kit_top).resolve())
    for top in tops:
        try:
            path.resolve().relative_to(top)
        except ValueError:
            continue
        raise EngineError(f"Refused: {raw} is inside the repo {top.name}; the {what} is never committed. Write it to "
                          "a temporary folder outside the repo.")
    try:
        return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeError as exc:
        raise EngineError(f"Refused: {raw} is not UTF-8 text.") from exc


SIGN_IN = ("Sign the host CLI in (gh auth login, or az login), then run the same words again.")


def reviewer(root: Path) -> str:
    """The signed-in host login. Since 2.0.0-alpha.47 a review names it as a thread record does: with none, this
    refuses, so nothing is posted or recorded (no fallback to git user.name or a made-up name)."""
    login = host_read.signed_in(root)
    if not login:
        raise EngineError("Refused: no signed-in host user was read, and a review record names the signed-in login. "
                          f"{SIGN_IN} Nothing was posted or recorded.")
    return login


def reviews(state: dict, number: int, repo_name: str | None) -> list[dict]:
    """The folded review.posted records of this pull request, oldest first: a review or a re-review only."""
    out = []
    for rec in (state.get("prs") or {}).values():
        for item in rec.get("reviews") or []:
            if item.get("number") == number and item.get("repo") == repo_name and item.get("kind") in REVIEW_KINDS:
                out.append(item)
    return sorted(out, key=lambda item: item.get("at", ""))


def _pr_id(state: dict, number: int, repo_name: str | None) -> str:
    for rec in (state.get("prs") or {}).values():
        if rec.get("number") == number and rec.get("repo") == repo_name and not rec.get("missing"):
            return rec["pr"]
    found = reviews(state, number, repo_name)
    return found[-1]["pr"] if found else new_id("pr")


# Re-review -----------------------------------------------------------------------


def rereview_plan(project: Path, ctx: dict, full: bool) -> dict:
    from crav1_2.repo import by_user, git_user, read_all_events, show_state  # noqa: PLC0415

    state = show_state(project)
    root = ctx["root"]
    found = reviews(state, ctx["number"], ctx["repo"])
    me = host_read.signed_in(root)  # a read: with no login there is no review of yours to start from
    head = rv.refs(ctx)["head_sha"] or ctx["pr"].get("head")
    if not found:
        return {"mode": "full", "reason": "no recorded review", "reviewer": me,
                "lines": ["Full review: no recorded review for it."]}
    # The re-review base is your own latest review or re-review (2.0.0-alpha.39): written for you (repo.by_user) and
    # by your host login, never the newest of anyone. A thread reply is no review and never moves it.
    events = [event for event in read_all_events(project) if event["type"] == "review.posted"
              and event["data"].get("number") == ctx["number"] and event["data"].get("repo") == ctx["repo"]
              and event["data"].get("kind") in REVIEW_KINDS]
    yours = [event for event in by_user(events, git_user(project)) if event["data"].get("reviewer") == me]
    if not yours:
        other = found[-1]
        return {"mode": "full", "reason": "another reviewer", "reviewer": me,
                "lines": [f"Earlier review by another reviewer on {str(other.get('at'))[:10]}.",
                          "Full review: you have no recorded review of it."]}
    last = {**yours[-1]["data"], "at": yours[-1].get("at")}
    if full:
        return {"mode": "full", "reason": "full was given", "reviewer": me, "lines": ["Full review: full was given."]}
    since = last["head"]
    if not head or sg.git(root, "merge-base", "--is-ancestor", since, head).returncode != 0:
        return {"mode": "full", "reason": "the recorded head is not an ancestor", "reviewer": me,
                "lines": [f"Full review: your last review's head {since[:12]} is not an ancestor of {str(head)[:12]} "
                          "(rewritten or not fetched)."]}
    commits = sg.out(root, "log", "--format=%h %s", f"{since}..{head}", *rv.NOT_KIT).splitlines()
    files = sg.out(root, "diff", "--name-only", f"{since}..{head}", *rv.NOT_KIT).splitlines()
    base = rv.refs(ctx)["base"]
    total = len(sg.out(root, "diff", "--name-only", f"{base}...{head}", *rv.NOT_KIT).splitlines()) if base else 0
    if total and len(files) * 2 >= total:
        return {"mode": "full", "reason": "half the files or more changed", "reviewer": me,
                "lines": [f"Full review: {len(files)} of {total} files changed since your last review."]}
    lines = [f"Re-review since your last review at {since[:12]} ({str(last.get('at'))[:10]}, {last['verdict']}):",
             f"Commits ({len(commits)}):", *(f"- {line}" for line in commits), f"Files ({len(files)}):",
             *(f"- {path}" for path in files), "Re-review reads only these."]
    if not commits:
        lines = [f"Nothing new since your last review at {since[:12]}."]
    return {"mode": "re-review", "since": since, "head": head, "commits": commits, "files": files, "reviewer": me,
            "lines": lines}


# Draft ---------------------------------------------------------------------------


def parse_findings(text: str) -> dict:
    lines = text.split("\n")
    if len([line for line in lines if line.strip()]) > MAX_LINES:
        raise EngineError(f"Refused: the findings file has more than {MAX_LINES} lines. Keep the findings short.")
    out = {key: [] for key, _ in SECTIONS}
    opening = None
    point = 0  # each finding's number in the file, so a skipped point is named as the user wrote it (alpha.39)
    for number, line in enumerate(lines, 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("opening:"):
            opening = line.split(":", 1)[1].strip()
            continue
        match = _LINE.match(line)
        if not match:
            raise EngineError(f"Refused: findings line {number} is not `blocker:`, `bug:`, `test:`, `question:` or "
                              "`opening:`, then optional <path>:<line> and the text.")
        point += 1
        out[match.group(1).lower()].append({"path": match.group(2), "line": int(match.group(3)) if match.group(3)
                                            else None, "text": match.group(4).strip(), "n": point,
                                            "kind": match.group(1).lower()})
    return {"items": out, "opening": opening}


# Dedup (2.0.0-alpha.39, owner rule of log 12-19 21:38) --------------------------------------------------------
# A review never repeats a point already raised on the pull request. The script matches first: the same file and
# line range as a thread, or the same claim in plain words. A weaker likeness is shown for the model to judge.

AROUND = 2
SAME_CLAIM, MAYBE = 0.75, 0.4
_STOP = frozenset((
    "the and for not but with from this that these those are was were has have had should would could will can its "
    "into onto than then there here when what which who why how all any each one two also only just very more most "
    "less our your you they them their please does did make made add").split())
_PLACE = re.compile(r"/blob/[0-9a-f]+/(?P<a>[^#\s]+)(?:#L(?P<al>\d+))?|\?path=/(?P<b>[^&\s]+)&version=GC[0-9a-f]+"
                    r"(?:&line=(?P<bl>\d+))?|^(?P<c>[^\s:]+\.[^\s:]+):(?P<cl>\d+)$|^(?P<d>[^\s:]+\.[A-Za-z0-9]+)$")


def claim_words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", str(text).lower()) if len(word) > 2 and word not in _STOP}


def _likeness(words: set[str], text: str) -> float:
    """How much of a point's words one earlier text (or one sentence of it) holds: 0 to 1."""
    best = 0.0
    for part in [text, *re.split(r"[\n.;!?]+", text)]:
        other = claim_words(part)
        if words and other:
            best = max(best, len(words & other) / len(words))
    return best


def _same_place(item: dict, row: dict) -> bool:
    if not item.get("path") or not row.get("file") or not item.get("line") or not row.get("line"):
        return False
    return (str(item["path"]).lstrip("/") == str(row["file"]).lstrip("/")
            and abs(int(item["line"]) - int(row["line"])) <= AROUND)


def raised(item: dict, rows: list[dict]) -> tuple[dict | None, dict | None]:
    """The earlier point this one repeats (with why), else None; and a weaker likeness for the model to judge."""
    words = claim_words(item["text"])
    weak = None
    for row in rows:
        if _same_place(item, row):
            return {**row, "why": "the same file and lines"}, None
        score = _likeness(words, row["text"])
        if score >= SAME_CLAIM:
            return {**row, "why": "the same point in plain words"}, None
        same_file = item.get("path") and row.get("file") and \
            str(item["path"]).lstrip("/") == str(row["file"]).lstrip("/")
        if weak is None and (score >= MAYBE or same_file):
            weak = {**row, "why": "the same file" if same_file and score < MAYBE else "some of the same words"}
    return None, weak


def security_line(project: Path, ctx: dict) -> str:
    """One chat line with the open security findings that bear on this pull request (2.0.0-alpha.39, A4 D9).

    The system's, the pull request's (or its head branch's) and its slice's. Shown in the chat review card only,
    never posted: it is kit bookkeeping, and the posted-text check refuses it."""
    from crav1_2 import ids  # noqa: PLC0415
    from crav1_2.critique import security_findings  # noqa: PLC0415
    from crav1_2.repo import show_state  # noqa: PLC0415

    state = show_state(project)
    runs = state.get("reviews") or {}
    slug = rv.slice_files(project, state, ctx["pr"].get("branch"), ctx["repo"])["slug"]
    refs = {pr_target_ref(ctx["number"]), ctx["pr"].get("branch"), slug} - {None}
    rows = [rec for rec in security_findings(state) if not rec.get("closed")
            and ((runs.get(rec.get("review")) or {}).get("target") == "system"
                 or (runs.get(rec.get("review")) or {}).get("ref") in refs)]
    if not rows:
        return "Security (shown here only, never posted): no open security finding."
    listed = "; ".join(f"{ids.handle(rec['finding'])} [{rec['severity']}] {rec['text']}" for rec in rows)
    return (f"Security (shown here only, never posted): {len(rows)} open security finding"
            f"{'s' if len(rows) != 1 else ''}: {listed}.")


def read_feedback(ctx: dict) -> dict:
    """Everything already said on the pull request, read-only (host_read pr-feedback)."""
    return host_read.host_word(ctx["root"], "pr-feedback", [str(ctx["number"])])


def dedup(found: dict, rows: list[dict]) -> tuple[dict, list[dict], list[dict]]:
    """The findings without the points already raised, the skipped points, and the ones for the model to judge."""
    kept = {key: [] for key, _ in SECTIONS}
    skipped, maybe = [], []
    for key, _title in SECTIONS:
        for item in found["items"][key]:
            hit, weak = raised(item, rows)
            if hit:
                skipped.append({**item, "raised": hit})
                continue
            kept[key].append(item)
            if weak:
                maybe.append({**item, "raised": weak})
    return {"items": kept, "opening": found["opening"]}, sorted(skipped, key=lambda row: row["n"]), \
        sorted(maybe, key=lambda row: row["n"])


def _by(row: dict) -> str:
    raised_ = row["raised"]
    where = raised_.get("where") or "the pull request"
    return f"by {raised_.get('author') or 'someone'} in {where}"


def skipped_lines(skipped: list[dict], maybe: list[dict]) -> list[str]:
    lines = [f"Skipped point {row['n']} ({row['kind']}: {row['text']}): already raised {_by(row)} "
             f"({row['raised']['why']})." for row in skipped]
    lines += [f"Point {row['n']} may repeat what was said {_by(row)} ({row['raised']['why']}): judge it; if it "
              "does, drop it from the findings file and draft again." for row in maybe]
    return lines


def body_points(body: str) -> list[dict]:
    """The points of a review block: each ``- `` line under Blockers, Bugs, Tests to add or Questions, with the
    file and line of the link under it."""
    titles = {title for _key, title in SECTIONS}
    lines = body.split("\n")
    out, inside = [], False
    for index, line in enumerate(lines):
        if line.strip() in titles:
            inside = True
            continue
        if line.strip().endswith(":") and not line.startswith(("-", " ")):
            inside = False
        if not inside or not line.startswith("- "):
            continue
        under = lines[index + 1].strip() if index + 1 < len(lines) else ""
        match = _PLACE.search(under)
        path = line_no = None
        if match:
            path = next((match.group(key) for key in "abcd" if match.group(key)), None)
            raw = next((match.group(key) for key in ("al", "bl", "cl") if match.group(key)), None)
            line_no = int(raw) if raw else None
        out.append({"n": len(out) + 1, "kind": "point", "text": line[2:].strip(), "path": path, "line": line_no})
    return out


def verdict_of(items: dict) -> str:
    if items["blocker"] or items["bug"]:
        return "changes-needed"
    if items["test"] or items["question"]:
        return "approve-with-comments"
    return "approve"


def link(place: dict, head: str, path: str, line: int | None) -> str:
    path = path.lstrip("/")
    if place.get("host") == "github" and place.get("owner"):
        return f"https://github.com/{place['owner']}/{place['repo']}/blob/{head}/{path}" + (f"#L{line}" if line
                                                                                               else "")
    if place.get("host") == "azure" and place.get("org"):
        return (f"https://dev.azure.com/{place['org']}/{place['project']}/_git/{place['repo']}?path=/{path}"
                f"&version=GC{head}" + (f"&line={line}" if line else ""))
    return f"{path}:{line}" if line else path


def block(found: dict, head: str, place: dict, since: dict | None = None, verdict: str | None = None,
          skipped: int = 0) -> tuple[str, str]:
    """The review block. ``verdict`` (2.0.0-alpha.39) is the verdict of every point, the skipped ones too, so a
    point already raised still counts; ``skipped`` says how many were left out as already raised."""
    items = found["items"]
    verdict = verdict or verdict_of(items)
    lines = []
    if since is not None:
        lines += [f"Re-review at {head[:12]}", "", "Since last time:"]
        lines += [f"- {line}" for line in since.get("commits") or []] or ["- no new commits"]
        lines.append("")
    lines.append(found["opening"] or f"I read the change at {head[:12]}.")
    lines += ["", f"Verdict: {VERDICT_TEXT[verdict]}"]
    if skipped:
        lines += ["", "I agree with the points already raised here and do not repeat them."]
    if not any(items.values()):
        lines += ["", "I have nothing to add."]
    for key, title in SECTIONS:
        if not items[key]:
            continue
        lines += ["", title]
        for item in items[key]:
            lines.append(f"- {item['text']}")
            lines.append("  " + (link(place, head, item["path"], item["line"]) if item["path"] else "the whole change"))
    return "\n".join(lines) + "\n", verdict


def draft_word(project: Path, number: int, name: str | None, rest: list[str], yes: bool) -> dict:
    keys = _keys(rest, ("findings-file", "kind"))
    if "findings-file" not in keys:
        raise EngineError("Refused: review draft needs the findings: findings-file <path>, written outside the repo.")
    kind = keys.get("kind", "review")
    if kind not in ("review", "re-review"):
        raise EngineError("Refused: review draft takes kind review or re-review.")
    ctx = rv.open_pr(project, number, name)
    found = parse_findings(_outside(project, ctx["root"], keys["findings-file"], "findings file"))
    head = rv.refs(ctx)["head_sha"] or ctx["pr"].get("head") or ""
    since = rereview_plan(project, ctx, False) if kind == "re-review" else None
    # Dedup (2.0.0-alpha.39): read what is already said, skip every point already raised, and say which.
    earlier = read_feedback(ctx)
    kept, skipped, maybe = dedup(found, earlier.get("feedback") or [])
    told = skipped_lines(skipped, maybe)
    if earlier["read"] != "ok":
        told = [f"Earlier comments not read: {earlier['reason']}. Nothing was skipped; read them on the host before "
                "you post."]
    # The security line (2.0.0-alpha.39, A4 D9): in the chat review card only, never in the block.
    security = security_line(project, ctx)
    out = {"wrote": False, "number": number, "head": head, "skipped": skipped, "maybe": maybe,
           "feedback_read": earlier["read"], "security": security}
    if skipped and not any(kept["items"].values()):
        return {**out, "verdict": verdict_of(found["items"]), "block": None,
                "text": "\n".join([*told, security]) + "\nNothing new to post: every point was already raised. "
                        "Nothing is posted.\n",
                "ending": "Run next: nothing needed now.\n"}
    text, verdict = block(kept, head, rv._remote_place(ctx["root"]), since, verdict_of(found["items"]),
                          len(skipped))
    # The draft gets the personal-data and secrets check before it is shown (2.0.0-alpha.49, C031).
    text, finds = _data_checked(project, text)
    checked = check_lines(finds, "the review block")
    out["data_check"] = checked
    said = "\n".join([*told, *checked, security]) + "\n\n"
    return {**out, "verdict": verdict, "block": text,
            "text": said + f"Verdict: {VERDICT_TEXT[verdict]}. The review block (paste-ready; nothing is posted):\n\n"
                    + text,
            "ending": rv.ending("Save the block outside the repo, then post it after one yes, or post it yourself:",
                                "post", number, ctx["repo"]).replace(
                f"`review post {number}", f"`review post {number} body-file <path>" + (f" head {head[:12]}" if head
                                                                                       else ""))}


# Findings as events (2.0.0-alpha.39) --------------------------------------------------


# The severity of a pull request finding, from its findings-file kind.
SEVERITY = {"blocker": "blocker", "bug": "major", "test": "minor", "question": "minor"}
# The run of a pull request review: an open read with no checklist, by the review-pr skill itself.
PR_CHECK, PR_AGENT = "carte-blanche", "review-pr"


def pr_target_ref(number: int) -> str:
    """The ref of a pull request review's run, the same words a kit review of that pull request uses."""
    return f"pull request {number}"


def pr_findings(state: dict, number: int) -> list[dict]:
    """The pull request findings (kind pr) recorded on this pull request, oldest first."""
    runs = state.get("reviews") or {}
    out = [rec for rec in (state.get("findings") or {}).values()
           if rec.get("kind") == "pr" and (runs.get(rec.get("review")) or {}).get("ref") == pr_target_ref(number)
           and (runs.get(rec.get("review")) or {}).get("target") == "pr"]
    return sorted(out, key=lambda rec: (rec.get("first_at") or "", rec.get("position", 0)))


def _where(item: dict) -> str | None:
    if not item.get("path"):
        return None
    return f"{item['path'].lstrip('/')}:{item['line']}" if item.get("line") else item["path"].lstrip("/")


def findings_word(project: Path, number: int, name: str | None, rest: list[str], yes: bool) -> dict:
    """``review findings <pr> findings-file <path> [yes]``: the review's findings as events (2.0.0-alpha.39, C113).

    One ``review.ran`` (target pr) and one ``finding.recorded`` (kind pr, kept) per finding, each with its FN handle,
    so the alpha.33 strike and bring-back work on it. A finding already recorded on this pull request (the same text
    and place) is not recorded again."""
    from crav1_2 import ids  # noqa: PLC0415
    from crav1_2.repo import append_events, show_state  # noqa: PLC0415

    keys = _keys(rest, ("findings-file",))
    if "findings-file" not in keys:
        raise EngineError("Refused: review findings needs the findings: findings-file <path>, written outside the repo.")
    ctx = rv.open_pr(project, number, name)
    found = parse_findings(_outside(project, ctx["root"], keys["findings-file"], "findings file"))
    state = show_state(project)
    known = {(rec.get("text"), rec.get("where")) for rec in pr_findings(state, number) if rec.get("state") == "kept"}
    rows, again = [], []
    for key, _title in SECTIONS:
        for item in found["items"][key]:
            row = {"severity": SEVERITY[key], "text": item["text"], **({"where": _where(item)} if _where(item) else {})}
            (again if (row["text"], row.get("where")) in known else rows).append(row)
    listed = "".join(f"- [{row['severity']}] {row['text']}" + (f" ({row['where']})" if row.get("where") else "")
                     + "\n" for row in rows)
    said = f"{len(again)} already recorded on pull request {number}, not again.\n" if again else ""
    if not rows:
        return {"wrote": False, "number": number, "handles": [], "again": len(again),
                "text": f"No new finding to record.\n{said}", "ending": "Run next: nothing needed now.\n"}
    if not yes:
        return {"wrote": False, "number": number, "handles": [], "again": len(again),
                "text": f"Would record {len(rows)} finding{'s' if len(rows) != 1 else ''} of pull request {number} "
                        f"(review.ran, finding.recorded kind pr, every one kept):\n{listed}{said}Wrote nothing.\n",
                "ending": rv.ending("Say yes to record exactly these; the skill adds yes to the same words:",
                                    "findings", number, ctx["repo"]).replace(
                    f"`review findings {number}", f"`review findings {number} findings-file <path>")}
    review = ids.new_id("review")
    events = [sg.event("review.ran", {"review": review, "check": PR_CHECK, "target": "pr",
                                      "ref": pr_target_ref(number), "agent": PR_AGENT})]
    handles = []
    for row in rows:
        finding = ids.new_id("finding")
        handles.append(ids.handle(finding))
        events.append(sg.event("finding.recorded", {"finding": finding, "review": review, **row, "state": "kept",
                                                    "kind": "pr"}))
    append_events(project, events)
    return {"wrote": True, "number": number, "review": review, "handles": handles, "again": len(again),
            "appended": [event["type"] for event in events],
            "text": f"Recorded {len(rows)} finding{'s' if len(rows) != 1 else ''} of pull request {number}, every one "
                    "kept:\n" + "".join(f"- {handle} " + line[2:] for handle, line in
                                        zip(handles, listed.splitlines(keepends=True))) + said,
            "ending": rv.ending("Draft the review block from the same findings:", "draft", number, ctx["repo"])
            .replace(f"`review draft {number}", f"`review draft {number} findings-file <path>")}


# Record --------------------------------------------------------------------------


def record_word(project: Path, number: int, name: str | None, rest: list[str], yes: bool) -> dict:
    from crav1_2.repo import require_init, show_state  # noqa: PLC0415

    if rest:
        raise EngineError(f"Refused: review record takes the pull request only. Got {rest[0]}.")
    require_init(project)
    _root, repo_name = sg.code_root(project, name)
    found = reviews(show_state(project), number, repo_name)
    lines = [f"Reviews recorded for pull request {number}: {len(found)}."]
    lines += [f"- {str(item.get('at'))[:10]} {item['kind']} by {item['reviewer']}: {item['verdict']} at "
              f"{item['head'][:12]}" for item in found]
    return {"wrote": False, "number": number, "reviews": found, "text": "\n".join(lines) + "\n",
            "ending": rv.ending("Pick it again to see what a re-review reads:", "pick", number, repo_name)}


# Post ----------------------------------------------------------------------------


def _verdict(keys: dict, body: str | None) -> str:
    if "verdict" in keys:
        if keys["verdict"] not in VERDICTS:
            raise EngineError(f"Refused: verdict is one of {', '.join(VERDICTS)}.")
        return keys["verdict"]
    match = _VERDICT_LINE.search(body or "")
    if not match:
        raise EngineError(f"Refused: name the verdict: verdict {'|'.join(VERDICTS)}.")
    return {text: key for key, text in VERDICT_TEXT.items()}[match.group(1)]


def compare(draft: str, posted: str) -> dict:
    counts = {"as drafted": 0, "changed": 0, "not in posted": 0, "added": 0}
    one, two = draft.strip().split("\n"), posted.strip().split("\n")
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=one, b=two, autojunk=False).get_opcodes():
        if tag == "equal":
            counts["as drafted"] += i2 - i1
        elif tag == "replace":
            counts["changed"] += min(i2 - i1, j2 - j1)
            counts["not in posted"] += max(0, (i2 - i1) - (j2 - j1))
            counts["added"] += max(0, (j2 - j1) - (i2 - i1))
        elif tag == "delete":
            counts["not in posted"] += i2 - i1
        else:
            counts["added"] += j2 - j1
    return counts


def _event(state: dict, number: int, repo_name: str | None, head: str, who: str, verdict: str, kind: str) -> dict:
    data = {"pr": _pr_id(state, number, repo_name), "number": number, "head": head, "reviewer": who,
            "verdict": verdict, "kind": kind}
    if repo_name:
        data["repo"] = repo_name
    return sg.event("review.posted", data)


def _kind(keys: dict) -> str:
    kind = keys.get("kind", "review")
    if kind not in REVIEW_KINDS:
        raise EngineError(f"Refused: kind is one of {', '.join(REVIEW_KINDS)}. A thread reply is not a review and is "
                          "never recorded as review.posted.")
    return kind


def head_read(ctx: dict, given: str | None = None) -> str:
    """The head the review read: the head on disk the draft was made from (2.0.0-alpha.39), never the host's.

    Refused in one line naming re-review when the host's head moved since the read: the host's head is not the head
    on disk, or ``given`` (the head the draft printed) is not the head on disk."""
    disk = rv.refs(ctx)["head_sha"]
    if not disk:
        raise EngineError(f"Refused: the head {ctx['pr'].get('branch')} is not here, so no review read it. Fetch it, "
                          "read it, then draft the review. Nothing was posted or recorded.")
    host = ctx["pr"].get("head")
    if given is not None and not re.fullmatch(r"[0-9a-f]{7,40}", given):
        raise EngineError(f"Refused: head takes the commit the draft printed. Got {given}.")
    moved = (host and host != disk and host) or (given and not disk.startswith(given) and given)
    if moved:
        where = ["repo", ctx["repo"]] if ctx["repo"] else []
        raise EngineError(f"Refused: the head moved since the read ({str(moved)[:12]}, the read was {disk[:12]}); "
                          f"nothing was posted or recorded: fetch it, then "
                          f"`{wt.command('review-pr', 're-review', str(ctx['number']), *where)}`.")
    return disk


def repeat_guard(ctx: dict, body: str) -> None:
    """Refuse a review block that repeats a point already raised (2.0.0-alpha.39); nothing is posted."""
    earlier = read_feedback(ctx)
    if earlier["read"] != "ok":
        return
    rows = earlier.get("feedback") or []
    repeats = [(item, raised(item, rows)[0]) for item in body_points(body)]
    repeats = [(item, hit) for item, hit in repeats if hit]
    if repeats:
        item, hit = repeats[0]
        raise EngineError(f"Refused: the review repeats {len(repeats)} point{'s' if len(repeats) != 1 else ''} already "
                          f"raised: \"{item['text']}\" was raised by {hit.get('author') or 'someone'} in "
                          f"{hit.get('where') or 'the pull request'} ({hit['why']}). Nothing was posted or recorded. "
                          "Draft it again (`review draft` skips it), then post.")


def post_word(project: Path, number: int, name: str | None, rest: list[str], yes: bool) -> dict:
    from crav1_2.repo import append_events, show_state  # noqa: PLC0415

    keys = _keys(rest, ("body-file", "verdict", "kind", "head"))
    if "body-file" not in keys:
        raise EngineError("Refused: review post needs the review block: body-file <path>, outside the repo "
                          "(`review draft` prints it).")
    kind = _kind(keys)
    ctx = rv.open_pr(project, number, name)
    root = ctx["root"]
    body = _outside(project, root, keys["body-file"], "review block")
    if not body.strip():
        raise EngineError(f"Refused: {keys['body-file']} is empty.")
    # 2.0.0-alpha.49 (C031): the personal-data and secrets check, before the preview, the post and the record. A
    # secret is always removed, never a choice; personal data follows the data policy, on by default.
    body, finds = _data_checked(project, body)
    check_plain(body, "the review")  # 2.0.0-alpha.28: before the preview too, so nothing unplain is ever shown as ready
    verdict = _verdict(keys, body)
    head = head_read(ctx, keys.get("head"))
    repeat_guard(ctx, body)
    who = reviewer(root)
    own = ctx["host"] == "github" and bool(ctx["pr"].get("author")) and ctx["pr"].get("author") == who
    vote = "comment-only" if own else VOTE[verdict]
    said = ("your own pull request: posted as a plain comment, with no vote" if own
            else ("the vote is not set here on Azure DevOps (a separate call, not built); set it on the host"
                  if ctx["host"] == "azure" else f"vote: {VOTE[verdict]}"))
    where = f" in repo {ctx['repo']}" if ctx["repo"] else ""
    checked = check_lines(finds, "the review")
    lines = [f"Would post one comment on pull request {number}{where} ({said}), verdict {VERDICT_TEXT[verdict]}, "
             f"kind {kind}, head {str(head)[:12]}, then append review.posted. Exactly this text:", "", body.rstrip("\n"),
             "", *checked, security_line(project, ctx)]
    if not yes:
        return {"wrote": False, "number": number, "verdict": verdict, "vote": vote, "own": own, "body": body,
                "data_check": checked, "text": "\n".join(lines) + "\n\nPosted nothing. Wrote nothing.\n",
                "ending": rv.ending("Say yes to post exactly this; the skill adds yes to the same words:", "post",
                                    number, ctx["repo"]).replace(f"`review post {number}",
                                                                 f"`review post {number} body-file <path>")}
    done = host_write.post_comment(root, number, body, vote)
    if not done.get("ok"):
        raise rv._unreachable(done, "Nothing was posted or recorded.")
    if not done.get("posted"):
        raise EngineError(f"Refused: the host did not take the review: {done.get('reason')}. Nothing was recorded, "
                          "and it is not retried by another route. Post it yourself, then `review posted`.")
    # The posted text, as the host returns it, is checked too before the record is saved (2.0.0-alpha.49): what the
    # host holds cannot be removed from here, so each find is named by kind and line, never the value.
    on_host = check_lines(_data_checked(project, done["text"])[1], "the posted text on the host") \
        if done.get("text") is not None else []
    state = show_state(project)
    append_events(project, [_event(state, number, ctx["repo"], head, who, verdict, kind)])
    text = [f"Posted the review on pull request {number}{where} ({said}). Appended review.posted.", *checked]
    counts = None
    if done.get("text") is not None:
        counts = compare(body, done["text"])
        text.append("Read back: " + ", ".join(f"{value} {key}" for key, value in counts.items()) + ".")
        if on_host:
            text += [*on_host, "Edit the comment on the host to remove them."]
    else:
        text.append("The host did not return the posted text, so it was not compared.")
    return {"wrote": True, "number": number, "verdict": verdict, "vote": vote, "own": own, "compared": counts,
            "data_check": checked, "posted_check": on_host, "appended": ["review.posted"], "text": "\n".join(text) + "\n",
            "ending": rv.ending("See where the pull request stands:", "status", number, ctx["repo"])}


def posted_word(project: Path, number: int, name: str | None, rest: list[str], yes: bool) -> dict:
    from crav1_2.repo import append_events, show_state  # noqa: PLC0415

    keys = _keys(rest, ("verdict", "kind", "head"))
    verdict = _verdict(keys, None)
    kind = _kind(keys)
    ctx = rv.open_pr(project, number, name)
    head = head_read(ctx, keys.get("head"))
    who = reviewer(ctx["root"])
    text = (f"Would record a {kind} you posted yourself on pull request {number}: verdict {verdict}, head "
            f"{str(head)[:12]}, reviewer {who}. Appends review.posted; nothing is sent to the host.")
    if not yes:
        return {"wrote": False, "number": number, "text": text + " Wrote nothing.\n",
                "ending": rv.ending("Say yes to record exactly this; the skill adds yes to the same words:", "posted",
                                    number, ctx["repo"])}
    append_events(project, [_event(show_state(project), number, ctx["repo"], head, who, verdict, kind)])
    return {"wrote": True, "number": number, "appended": ["review.posted"],
            "text": f"Recorded the {kind} on pull request {number}. Appended review.posted.\n",
            "ending": rv.ending("See where the pull request stands:", "status", number, ctx["repo"])}
