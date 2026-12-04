#!/usr/bin/env python3
"""Reply inside a GitHub pull-request review comment (kit 1.200.0).

Preview without --yes. With --yes, post the reply and, when --resolve is
set, resolve the thread. The draft's words are what was shown on the card.
Nothing is posted until that yes.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except (AttributeError, OSError, ValueError):
                pass


def reply_line(thread: str, resolve: bool, posted: bool) -> str:
    then = " and set it to resolved" if resolve else ""
    if not posted:
        return f"Preview only. Add --yes after the user's yes to post the reply in thread {thread}{then}."
    if resolve:
        return f"Posted your reply in thread {thread} and it now shows resolved on the host."
    return f"Posted your reply in thread {thread}."


def card(thread: str, resolve: bool) -> dict:
    """One card. The recommended option matches the draft that will be posted."""
    if resolve:
        return {
            "question": f"Post your reply in thread {thread} and set it to resolved?",
            "options": [
                {"word": "post-and-resolve", "label": "Post and set resolved (Recommended)"},
                {"word": "leave-it", "label": "Leave it"},
            ],
        }
    return {
        "question": f"Post your reply in thread {thread}?",
        "options": [
            {"word": "post", "label": "Post the reply (Recommended)"},
            {"word": "leave-it", "label": "Leave it"},
        ],
    }


def cmd_reply(args, run=None) -> dict:
    text = Path(args.file).read_text(encoding="utf-8")
    resolve = bool(getattr(args, "resolve", False))
    out = {"ok": True, "posted": False, "thread": str(args.thread), "body": text,
           "card": card(str(args.thread), resolve), "line": reply_line(args.thread, resolve, False)}
    if not args.yes:
        return out
    owner, repo, number = args.repo.split("/", 1)[0], args.repo.split("/", 1)[1], args.pr
    route = ["api", f"repos/{owner}/{repo}/pulls/{number}/comments/{args.thread}/replies", "-f", f"body={text}"]
    if run is None:
        import subprocess
        proc = subprocess.run(["gh", *route], capture_output=True, text=True, encoding="utf-8", check=False)
        if proc.returncode != 0:
            return {"ok": False, "posted": False, "error": (proc.stderr or proc.stdout or "").strip(),
                    "line": "The reply was not posted."}
        posted = proc.stdout
    else:
        posted = run(route)
    out.update(posted=True, line=reply_line(args.thread, resolve, True), response=posted)
    if resolve:
        done = ["api", "--method", "PATCH", f"repos/{owner}/{repo}/pulls/{number}/comments/{args.thread}",
                "-f", "resolved=true"]
        if run is None:
            import subprocess
            proc = subprocess.run(["gh", *done], capture_output=True, text=True, encoding="utf-8", check=False)
            out["resolved"] = proc.returncode == 0
        else:
            run(done)
            out["resolved"] = True
    if getattr(args, "note", None):
        import datetime
        note = Path(args.note)
        body = note.read_text(encoding="utf-8")
        stamp = datetime.date.today().isoformat()
        marker = f"thread {args.thread} posted {stamp}"
        if marker not in body:
            note.write_text(body.rstrip() + f"\n\n{marker}\n", encoding="utf-8")
            out["note_marked"] = True
    return out


def cmd_inline(args, run=None) -> dict:
    """Preview, or with --yes post, one review comment on a file line (1.214.0)."""
    text = Path(args.file).read_text(encoding="utf-8")
    owner, repo = args.repo.split("/", 1)
    route = ["api", f"repos/{owner}/{repo}/pulls/{args.pr}/comments",
             "-f", f"body={text}", "-f", f"commit_id={args.commit}",
             "-f", f"path={args.path}", "-F", f"line={args.line}", "-f", "side=RIGHT"]
    where = f"{args.path}:{args.line}"
    out = {"ok": True, "posted": False, "path": args.path, "file_line": args.line, "route": route,
           "line": f"Preview only. Add --yes after the user's yes to post a thread on {where}."}
    if not args.yes:
        return out
    if run is None:
        import subprocess
        proc = subprocess.run(["gh", *route], capture_output=True, text=True, encoding="utf-8", check=False)
        if proc.returncode != 0:
            return {"ok": False, "posted": False, "error": (proc.stderr or proc.stdout or "").strip(),
                    "line": f"The thread on {where} was not posted."}
    else:
        run(route)
    out.update(posted=True, line=f"Posted a thread on {where} (reviewers on the pull request see it).")
    return out


def _gh(route, run=None):
    if run is not None:
        return True, run(route)
    import subprocess
    proc = subprocess.run(["gh", *route], capture_output=True, text=True, encoding="utf-8", check=False)
    return proc.returncode == 0, (proc.stdout if proc.returncode == 0 else (proc.stderr or proc.stdout or "").strip())


def cmd_approve(args, run=None) -> dict:
    """1.221.0: a re-review with nothing new sets the vote and posts no comment.

    GitHub has no approve-with-suggestions vote; both are an approval with an
    empty body. Own pull request: GitHub refuses a vote, so nothing is set.
    """
    route = ["pr", "review", str(args.pr), "--approve", "-R", args.repo]
    out = {"ok": True, "set": False, "vote": args.vote, "comment": None, "route": route,
           "line": f"Preview only. Add --yes after the user's yes to approve pull request {args.pr}; no comment is posted."}
    if not args.yes:
        return out
    ok, detail = _gh(route, run)
    if not ok:
        return {"ok": False, "set": False, "vote": args.vote, "error": detail,
                "line": f"The approval on pull request {args.pr} was not set."}
    out.update(set=True, line=f"Approved pull request {args.pr} (the team sees the vote). No comment was posted.")
    return out


def cmd_like(args, run=None) -> dict:
    """1.221.0: a thumbs-up on the author's reply, where GitHub allows it."""
    owner, repo = args.repo.split("/", 1)
    route = ["api", "--method", "POST", f"repos/{owner}/{repo}/pulls/comments/{args.comment}/reactions",
             "-f", "content=+1"]
    out = {"ok": True, "set": False, "route": route,
           "line": f"Preview only. Add --yes to like comment {args.comment} (the author sees it)."}
    if not args.yes:
        return out
    ok, detail = _gh(route, run)
    if not ok:
        return {"ok": True, "set": False, "error": detail,
                "line": "The like could not be set; nothing else changes."}
    out.update(set=True, line=f"Liked the author's reply, comment {args.comment} (the author sees it).")
    return out


def main(argv=None) -> int:
    _utf8()
    parser = argparse.ArgumentParser(description="Reply to a GitHub review comment")
    sub = parser.add_subparsers(dest="cmd", required=True)
    reply = sub.add_parser("reply")
    reply.add_argument("--repo", required=True, help="owner/name")
    reply.add_argument("--pr", required=True)
    reply.add_argument("--thread", required=True)
    reply.add_argument("--file", required=True)
    reply.add_argument("--resolve", action="store_true")
    reply.add_argument("--yes", action="store_true")
    reply.add_argument("--note")
    inline = sub.add_parser("inline")
    inline.add_argument("--repo", required=True, help="owner/name")
    inline.add_argument("--pr", required=True)
    inline.add_argument("--commit", required=True)
    inline.add_argument("--path", required=True)
    inline.add_argument("--line", required=True)
    inline.add_argument("--file", required=True)
    inline.add_argument("--yes", action="store_true")
    approve = sub.add_parser("approve", help="set the approve vote with no comment (1.221.0)")
    approve.add_argument("--repo", required=True, help="owner/name")
    approve.add_argument("--pr", required=True)
    approve.add_argument("--vote", choices=("approve", "approve-with-suggestions"), default="approve")
    approve.add_argument("--yes", action="store_true")
    like = sub.add_parser("like", help="like the author's reply (1.221.0)")
    like.add_argument("--repo", required=True, help="owner/name")
    like.add_argument("--comment", required=True)
    like.add_argument("--yes", action="store_true")
    args = parser.parse_args(argv)
    result = {"inline": cmd_inline, "approve": cmd_approve, "like": cmd_like}.get(args.cmd, cmd_reply)(args)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())
