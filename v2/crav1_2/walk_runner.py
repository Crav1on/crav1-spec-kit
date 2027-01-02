"""The walk runner (2.0.0-alpha.34): ``flow next <flow> <slug>`` names the next part and its packet. Writes nothing.

The walk skill, given a slug and no word, runs a 2.0 spec part by part, and runs parts only through this word (decision M). Each
part runs in one fresh worker (decision N): the packet below is everything that worker starts with, and the part's
``part-finish ... handover-file <path>`` stores its handover on ``part.finished`` for the next part's packet.

The next part is the first part, in flow order, that this user has not finished, or that is reopened: by a changed
input (the fingerprints in ``parts``), by ``part-reopen``, or by a kept architecture finding whose ``where`` names
it and that came after the part last finished. An edit to one spec section reruns only the parts that read it, and
the parts after them that read what those write; an untouched part is not rerun.

Resume reads only this user's part events (``repo.by_user``): another user's ``part.finished`` never skips a part
for this user. The gates come first: the first card of a walk runs the architecture check and offers the security
check once (A4 D6), and a new spec's walk (no ``part.finished`` yet) runs carte-blanche by default (A4 D8).
"""

from __future__ import annotations

from pathlib import Path

from crav1_2 import words as wt
from crav1_2.ending import _check as check_ending
from crav1_2.flows import FlowError, find_part, load_clean, ordered_parts, show_part, show_ref
from crav1_2.fold import fold_events, part_key
from crav1_2.ids import handle
from crav1_2.repo import by_user, git_user

PACKET_READS = 12  # inputs named in one packet; the worker reads the spec itself for the rest


def _records(events: list[dict], flow: dict, slug: str, user: str | None) -> dict[str, dict]:
    """part id -> this user's folded part record (their part.* events only)."""
    state = fold_events([event for event in by_user(events, user) if event["type"].startswith("part.")])
    out = {}
    for part in flow["parts"]:
        rec = (state.get("parts") or {}).get(part_key(flow["id"], slug, part["id"]))
        if rec:
            out[part["id"]] = rec
    return out


def _positions(events: list[dict], flow: dict, slug: str, user: str | None) -> tuple[dict[str, int], dict[str, int]]:
    """(part id -> log position of this user's last finish, finding id -> log position of its latest record).
    Positions, not times: a finish and a finding written in the same second still compare in log order."""
    finished: dict[str, int] = {}
    found: dict[str, int] = {}
    for index, event in enumerate(events):
        data = event.get("data") or {}
        if (event["type"] == "part.finished" and event.get("for") == user and data.get("flow") == flow["id"]
                and data.get("spec") == slug):
            finished[data["part"]] = index
        elif event["type"] == "finding.recorded":
            found[data.get("finding")] = index
    return finished, found


def finding_reopens(state: dict, flow: dict, slug: str, positions: tuple[dict, dict]) -> dict[str, dict]:
    """part id -> the kept architecture finding on this spec whose ``where`` names the part (its id or its plain
    name) and that was recorded after this user's last finish of the part. The oldest such finding per part."""
    finished, found = positions
    reviews = state.get("reviews") or {}
    out: dict[str, dict] = {}
    for rec in sorted((state.get("findings") or {}).values(), key=lambda rec: (rec.get("at", ""), rec["finding"])):
        review = reviews.get(rec.get("review")) or {}
        if (rec.get("state") != "kept" or rec.get("closed") or rec.get("missing") or review.get("check") != "architecture"
                or review.get("ref") != slug):
            continue
        where = str(rec.get("where") or "").lower()
        for part in flow["parts"]:
            if part["id"] not in where and part["name"].lower() not in where:
                continue
            if found.get(rec["finding"], -1) > finished.get(part["id"], -1) and part["id"] not in out:
                out[part["id"]] = rec
    return out


def _gates(state: dict, events: list[dict], slug: str, user: str | None, records: dict) -> list[dict]:
    """The review gates before the first part: architecture at a walk's first card, security offered once, and
    carte-blanche on a new spec (no part.finished by anyone yet)."""
    if records:
        return []
    ran = {(rec.get("check"), rec.get("ref")) for rec in (state.get("reviews") or {}).values()}
    gates = []
    if ("architecture", slug) not in ran:
        gates.append({"check": "check-architecture", "runs": True,
                      "why": "The walk's first card checks the architecture of the spec"})
    if ("security", slug) not in ran:
        gates.append({"check": "check-security", "runs": False,
                      "why": "Offered once: check the security of the spec too, or skip it"})
    finished = any(rec.get("spec") == slug and rec.get("finished_at") for rec in (state.get("parts") or {}).values())
    if not finished and ("carte-blanche", slug) not in ran:
        gates.append({"check": "carte-blanche", "runs": True,
                      "why": "A new spec's walk opens with one open look at it"})
    for gate in gates:
        gate["command"] = wt.command("review", gate["check"], slug)
    return gates


def _previous_handover(flow: dict, records: dict[str, dict], part_id: str) -> dict | None:
    """The handover of the nearest part before this one, in flow order, that this user finished with one."""
    order = [part["id"] for part in ordered_parts(flow)]
    for pid in reversed(order[:order.index(part_id)]):
        rec = records.get(pid) or {}
        if rec.get("state") == "finished" and rec.get("handover"):
            return {"part": pid, "text": rec["handover"], "at": rec.get("finished_at")}
    return None


def flow_next(repo: Path, flow_name: str, slug: str, user: str | None = None) -> dict:
    """``flow next <flow> <slug> [user <name>]``: the next part and the packet for its one fresh worker. Read-only."""
    from crav1_2.parts import SliceView, plan_parts  # noqa: PLC0415

    flow = load_clean(flow_name, repo)
    user = user if user is not None else git_user(repo)
    view = SliceView(repo, slug, flow)
    records = _records(view.events, flow, slug, user)
    reopens = finding_reopens(view.state, flow, slug, _positions(view.events, flow, slug, user))
    finding = None
    if reopens:
        first = next(part for part in ordered_parts(flow) if part["id"] in reopens)
        finding = {"part": first, "what": first["writes"][0]}
    result = plan_parts(view, finding, records=records)
    for row in result["rerun"]:
        found = reopens.get(row["part"])
        if found:
            row["reason"] = f"a kept architecture finding names it ({handle(found['finding'])}): {found.get('text', '')}"
            row["finding"] = found["finding"]
    gates = _gates(view.state, view.events, slug, user, records)
    out = {"flow": flow["id"], "spec": slug, "user": user, "wrote": False, "gates": gates, "next": None,
           "rerun": [row["part"] for row in result["rerun"]], "skipped": [row["part"] for row in result["skipped"]],
           "read": list(view.read)}
    if result["rerun"]:
        row = result["rerun"][0]
        part = find_part(flow, row["part"])
        out["next"] = _packet(view, flow, part, row, records, slug, reopens.get(part["id"]))
    out["run_next"] = _ending(out, slug)
    out["if_refused"] = _if_refused(out, slug)
    out["text"] = _text(out, flow)
    return out


def _if_refused(out: dict, slug: str) -> str | None:
    """A refused start of the word the ending names is never a reason to stop (C005): follow its skill file."""
    gate = next((gate for gate in out["gates"] if gate["runs"]), None)
    if gate:
        return wt.refused_start("review", gate["check"], slug)
    if out["next"] is None:
        return wt.refused_start("walk", "ready-check", slug)
    return None


def _packet(view, flow: dict, part: dict, row: dict, records: dict, slug: str, finding: dict | None) -> dict:
    """The short input packet for one fresh worker: what to read, what to write, why, and the previous handover."""
    reads = [show_ref(view.named(item)) for item in part["reads"]]
    packet = {
        "part": part["id"],
        "name": part["name"],
        "step": part.get("step"),
        "reason": row["reason"],
        "reads": reads[:PACKET_READS],
        "writes": [show_ref(view.named(item)) for item in part["writes"]],
        "previous_handover": _previous_handover(flow, records, part["id"]),
        "start": f"part-start {flow['id']} {slug} {part['id']}",
        "finish": f"part-finish {flow['id']} {slug} {part['id']} handover-file <path>",
        # The part runs inside the walk's step (C005): no second start, no Run next of its own.
        "inside": wt.INSIDE,
    }
    if finding:
        what = view.named(part["writes"][0])
        packet["reopen"] = (f"part-reopen {flow['id']} {slug} {part['id']} {part['writes'][0]['code']} "
                            f"because finding {handle(finding['finding'])}")
        packet["finding"] = {"finding": finding["finding"], "text": finding.get("text", ""), "what": show_ref(what)}
    return packet


def _ending(out: dict, slug: str) -> str:
    gate = next((gate for gate in out["gates"] if gate["runs"]), None)
    if gate:
        text = wt.run_next(f"{gate['why']}, before the first part (one fresh agent):", "review", gate["check"], slug)
    elif out["next"]:
        shown = show_part({"id": out["next"]["part"], "name": out["next"]["name"]})
        text = wt.run_next(f"Run {shown} in one fresh worker with the packet above, then walk on:", "walk", None,
                           slug)
    else:
        text = wt.run_next("Every part of the flow is finished and nothing it reads changed. See which tasks are "
                           "ready:", "walk", "ready-check", slug)
    check_ending(text)
    return text


def _text(out: dict, flow: dict) -> str:
    lines = [f"Next part for {out['spec']}, flow {show_part({'id': flow['id'], 'name': flow['name']})} "
             "(read-only, kit 2.0 engine)", ""]
    if out["gates"]:
        lines.append("Gates first:")
        for gate in out["gates"]:
            lines.append(f"- {gate['why']}: `{gate['command']}`" + ("" if gate["runs"] else " (offered)"))
        lines.append("")
    packet = out["next"]
    if packet is None:
        lines.append("Next part: none. Every part is finished for you and nothing it reads changed.")
    else:
        lines.append(f"Next part: {show_part({'id': packet['part'], 'name': packet['name']})}: {packet['reason']}.")
        lines.append("Packet for one fresh worker:")
        lines.append("- Reads: " + (", ".join(packet["reads"]) or "nothing") + ".")
        lines.append("- Writes: " + ", ".join(packet["writes"]) + ".")
        handover = packet["previous_handover"]
        if handover:
            lines.append(f"- Handover from {handover['part']}:")
            lines += [f"  {line}" for line in handover["text"].splitlines()]
        else:
            lines.append("- Handover: none yet.")
        if packet.get("reopen"):
            lines.append(f"- Record the reopen first: `{packet['reopen']}`")
        lines.append(f"- Start: `{packet['start']}`")
        lines.append(f"- Finish: `{packet['finish']}`")
        lines.append(f"- Inside: {packet['inside']}")
    if out["skipped"]:
        lines.append("")
        lines.append("Untouched, not rerun: " + ", ".join(out["skipped"]) + ".")
    lines += ["", "Source: " + (", ".join(out["read"]) or "no spec files and no event log"), "Wrote nothing.", ""]
    if out.get("if_refused"):
        lines += [out["if_refused"], ""]
    lines.append(out["run_next"].rstrip("\n"))
    return "\n".join(lines) + "\n"


def next_word(repo: Path, words: list[str]) -> dict:
    """``flow next <flow> <slug> [user <name>]``."""
    words = list(words)
    user = None
    if "user" in words:
        at = words.index("user")
        if at + 1 >= len(words):
            raise FlowError("Refused: user takes a name, as in `user person A`.")
        user = words[at + 1]
        del words[at:at + 2]
    if len(words) != 2:
        raise FlowError("Refused: flow next takes the flow and the spec slug, as in "
                        "`flow next tighten-and-plan <slug>`.")
    return flow_next(repo, words[0], words[1], user)
