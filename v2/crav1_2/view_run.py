"""The `view` word: write every generated view from the folded log (2.0.0-alpha.12).

A view file is written only when its body changes, so running `view` twice
changes nothing. An authored file at a view's path (a 1.x tasks.md) is never
overwritten; the reply names it and the one-time import that turns it into
a view. A committed view that a git merge left with conflict markers is
rebuilt from the merged log, never resolved by hand.
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import generated as gen
from crav1_2.order import tip
from crav1_2.names import SYSTEM_DIR
from crav1_2.paths import PROJECT_DIR, guarded_view_write, view_rel


def views_on(repo: Path) -> bool:
    """Views are on once `view` (or the import) has run and written the ready view."""
    return (repo / view_rel("ready.md")).is_file() and (repo / PROJECT_DIR / "engine.json").is_file()


def refresh(repo: Path, hold: set[str] | None = None, force: set[str] | None = None) -> dict:
    """After every engine command: rebuild the views that no longer match the log. Nothing when views are off."""
    if not views_on(repo):
        return {"wrote": []}
    return write_views(repo, view_state(repo), upto=log_tip(repo), hold=hold, force=force)


def bodies(state: dict, now: str | None = None) -> dict[str, str]:
    """Path -> body (no header) of every generated view for this state."""
    from crav1_2.spec_views import spec_bodies

    from crav1_2.sot_views import sot_bodies

    out = spec_bodies(state)
    out.update(sot_bodies(state, now))
    return out


def log_tip(repo: Path) -> str | None:
    from crav1_2.repo import read_all_events

    return tip(read_all_events(repo))


def write_views(repo: Path, state: dict, *, upto: str | None, hold: set[str] | None = None,
                force: set[str] | None = None, replace_1x: set[str] | None = None,
                only: set[str] | None = None) -> dict:
    """Write changed views. ``hold``: paths with an open hand-edit card, left as they are.

    ``force``: paths rewritten even when the body is the same (a recorded
    hand edit moves their upto line). ``replace_1x``: authored tasks.md files
    the import turns into views. ``only``: write just these views
    (``design commit`` writes the designs view even when views are off).
    """
    hold = hold or set()
    force = force or set()
    replace_1x = replace_1x or set()
    wrote: list[str] = []
    kept: list[str] = []
    rebuilt: list[str] = []
    replaced: list[str] = []
    ignore = repo / gen.SOT_IGNORE
    if not ignore.is_file() or ignore.read_bytes() != gen.SOT_IGNORE_TEXT:
        guarded_view_write(repo, gen.SOT_IGNORE, gen.SOT_IGNORE_TEXT)
        wrote.append(gen.SOT_IGNORE)
    for rel, body in sorted(bodies(state).items()):
        if rel in hold or (only is not None and rel not in only):
            continue
        path = repo / rel
        old = None
        if path.is_file():
            try:
                old = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                old = None
            if old is not None and not gen.is_generated(old) and rel not in replace_1x:
                if gen.replaces_hand_written(rel):
                    replaced.append(rel)  # a hand-written work-item.md: the view replaces it (2.0.0-alpha.45)
                elif gen.has_conflict(old) and gen.HEADER in old:
                    rebuilt.append(rel)
                else:
                    kept.append(rel)
                    continue
        if old is not None and gen.is_generated(old) and gen.has_conflict(old):
            rebuilt.append(rel)
        elif old is not None and gen.is_generated(old) and rel not in force:
            _upto, old_body = gen.split(old)
            if old_body == body.rstrip("\n") + "\n":
                continue
        if rel.startswith(SYSTEM_DIR + "/"):
            # A generated system page (repos.md) goes through the system notes' one writer (2.0.0-alpha.29).
            from crav1_2.system_notes import write_system_page  # noqa: PLC0415

            write_system_page(repo, rel, gen.wrap(body, upto), kind="generated")
        else:
            guarded_view_write(repo, rel, gen.wrap(body, upto).encode("utf-8"),
                               replace_1x=rel in replace_1x or rel in rebuilt or rel in replaced)
        wrote.append(rel)
    out = {"wrote": wrote, "kept_authored": kept, "rebuilt_after_merge": rebuilt}
    if replaced:
        out["replaced_hand_written"] = replaced
    return out


def view_word(repo: Path, hold: set[str] | None = None, force: set[str] | None = None) -> dict:
    """`python -m crav1_2 view`: write every changed view. Turns views on for the next commands.

    ``hold``: files with an open hand-edit card stay as they are until the card is answered.
    """
    from crav1_2.repo import require_init

    require_init(repo)
    state = view_state(repo)
    result = write_views(repo, state, upto=log_tip(repo), hold=hold, force=force)
    result["wrote"] += _sot_pages(repo, state)
    result["text"] = view_text(result)
    return result


def view_state(repo: Path) -> dict:
    """The folded state, plus which items came from the personal log (they stay out of committed views).

    Since 2.0.0-alpha.24 it also carries the log in true order and each slice's spec.md acceptance items
    (``acceptance``), which verify.md reads.
    """
    from crav1_2.repo import read_local_events, show_state
    from crav1_2.verify import acceptance_by_slug

    state = show_state(repo)
    state["personal_items"] = sorted({
        value for event in read_local_events(repo) for value in (event.get("data") or {}).values()
        if isinstance(value, str) and value.startswith("todo_")
    })
    state["log_events"] = ordered_log(repo)
    state["acceptance"] = acceptance_by_slug(repo, state)
    # The feature list reads which slices have a 2.0 spec.md (2.0.0-alpha.31): authored, not in the log.
    from crav1_2.spec_new import specs_2_0  # noqa: PLC0415

    state["specs_2_0"] = specs_2_0(repo, state)
    from crav1_2.repos import for_views  # noqa: PLC0415  the repos page reads the record, not the log (2.0.0-alpha.26)

    from crav1_2.paths import REPOS_JSON  # noqa: PLC0415

    # False: no record yet, so no page; None: a record the engine cannot read; else its entries.
    state["repos_record"] = for_views(repo) if (repo / REPOS_JSON).is_file() else False
    return state


def write_repos_view(repo: Path) -> list[str]:
    """Rebuild the generated repos page after repos.json changed (2.0.0-alpha.26), whether views are on or not."""
    from crav1_2.generated import REPOS_VIEW  # noqa: PLC0415

    return write_views(repo, view_state(repo), upto=log_tip(repo), only={REPOS_VIEW})["wrote"]


def ordered_log(repo: Path, upto: str | None = None) -> list[dict]:
    """The log in true order, each id once, up to and including ``upto`` (2.0.0-alpha.24: verify.md reads it)."""
    from crav1_2.fold import _dedup
    from crav1_2.order import true_order
    from crav1_2.repo import read_all_events

    ordered = true_order(_dedup(read_all_events(repo))[0])
    if upto is not None:
        ids = [event["id"] for event in ordered]
        if upto in ids:
            ordered = ordered[: ids.index(upto) + 1]
    return ordered


def _sot_pages(repo: Path, state: dict) -> list[str]:
    """The older SoT pages (index, facts, decisions, assumptions, notes), written when they change."""
    from crav1_2.paths import guarded_write
    from crav1_2.refs import names_for
    from crav1_2.views import view_files

    wrote = []
    from crav1_2.repos import for_views  # noqa: PLC0415  read once; citations become links (2.0.0-alpha.19)

    for rel, text in view_files(state, names_for(repo, state=state), views=True, repos=for_views(repo)).items():
        path = repo / rel
        data = text.encode("utf-8")
        if path.is_file() and path.read_bytes() == data:
            continue
        guarded_write(repo, rel, data)
        wrote.append(rel)
    return wrote


def view_text(result: dict) -> str:
    lines = []
    views = [rel for rel in result["wrote"] if rel != gen.SOT_IGNORE]
    lines.append(f"Wrote {len(views)} generated view{'s' if len(views) != 1 else ''}." if views
                 else "Every generated view already matches the log.")
    for rel in result.get("rebuilt_after_merge") or []:
        lines.append(f"Rebuilt `{rel}` from the merged log; a merge conflict in a view is never resolved by hand.")
    for rel in result.get("replaced_hand_written") or []:
        lines.append(f"Replaced the hand-written `{rel}` with its view: the work item ids come from the log now.")
    for rel in result.get("kept_authored") or []:
        lines.append(f"Kept `{rel}`: it is a 1.x file. `python -m crav1_2 import-1x` turns it into a view.")
    return "\n".join(lines) + "\n"
