"""Event types added in 2.0.0-alpha.11, in six groups, checked from one table.

Every item is named by its stable id (``crav1_2.ids``): ``task_<ULID>``,
``branch_<ULID>`` and so on. Labels are plain fields; a new label is an
``item.renamed`` event. Facts learned from outside (a merge, a deleted branch)
carry ``seen``: git, host, walk, or user.

Groups:
1. branches and pull requests: branch.created, pr.opened, pr.merged, pr.closed, branch.deleted
2. tasks and verify: task.created, task.changed, task.ticked, task.unticked, task.removed, verify.recorded
3. identity: slice.created, item.renamed
4. questions and approvals: question.opened, question.answered, approval.requested, approval.recorded
   (``answer.matched`` gains a by-id form in ``crav1_2.schema``)
5. claims and todos: claim.taken, claim.released, todo.added, todo.closed, todo.reopened (alpha.12)
6. designs and stages: design.opened, stage.defined, stage.changed, stage.settled

The table says, per type, each data key, what shape it has, and whether it is
required. Shapes: ``id:<kind>`` (a 2.0 id of that kind), ``ref:<kind>`` (a 2.0
id or a legacy counting id, such as D-0001 for a decision), ``ids:<kind>`` (a
list of those, may be empty), ``refs`` (a list of any item ids), ``text``,
``name`` (a branch name), ``slug``, ``number``, ``commit``, ``utc`` (a time in
UTC with Z), ``date``, ``seen``, ``result``, ``task-or-null``.
"""

from __future__ import annotations

import re
from datetime import datetime

from crav1_2 import ids

SEEN = ("git", "host", "walk", "user")
RESULTS = ("verified", "failed", "unverified")
UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z$")
COMMIT = re.compile(r"^[0-9a-f]{7,40}$")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
BRANCH_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,200}$")

R, O = True, False  # required, optional
TYPES: dict[str, tuple[tuple[str, str, bool], ...]] = {
    # 1. Branches and pull requests.
    "branch.created": (("branch", "id:branch", R), ("name", "name", R), ("repo", "text", O),
                       ("base", "name", R), ("slice", "id:slice", R), ("tasks", "ids:task", R)),
    "pr.opened": (("pr", "id:pr", R), ("repo", "text", O), ("number", "number", R),
                  ("branch", "id:branch", R), ("into", "name", R)),
    "pr.merged": (("pr", "id:pr", R), ("commit", "commit", R), ("on", "utc", R), ("seen", "seen", R)),
    "pr.closed": (("pr", "id:pr", R), ("reason", "text", R), ("by", "text", O), ("seen", "seen", O)),
    "branch.deleted": (("branch", "id:branch", R), ("seen", "seen", R)),
    # 2. Tasks and verify.
    "task.created": (("task", "id:task", R), ("slice", "id:slice", R), ("label", "text", R),
                     ("after_tasks", "ids:task", O)),
    "task.changed": (("task", "id:task", R), ("after_tasks", "ids:task", O), ("links", "refs", O)),
    "task.ticked": (("task", "id:task", R), ("seen", "seen", O)),
    "task.unticked": (("task", "id:task", R), ("seen", "seen", O)),
    "task.removed": (("task", "id:task", R), ("replaced_by", "task-or-null", O)),
    "verify.recorded": (("task", "id:task", R), ("result", "result", R), ("how", "text", R)),
    # 3. Identity.
    "slice.created": (("slice", "id:slice", R), ("slug", "slug", R), ("label", "text", R)),
    "item.renamed": (("item", "ref:any", R), ("label", "text", R)),
    # 4. Questions and approvals.
    "question.opened": (("question", "id:question", R), ("slice", "id:slice", R), ("text", "text", R)),
    "question.answered": (("question", "id:question", R), ("answer", "text", R), ("refs", "refs", O)),
    "approval.requested": (("approval", "id:approval", R), ("role", "text", R), ("holds", "ids:task", R),
                           ("slice", "id:slice", O)),
    "approval.recorded": (("approval", "id:approval", R), ("role", "text", R)),
    # 5. Claims and todos.
    "claim.taken": (("claim", "id:claim", R), ("branch", "id:branch", R), ("tasks", "ids:task", R),
                    ("owner", "text", R), ("until", "utc", R)),
    "claim.released": (("claim", "id:claim", R), ("why", "text", R)),
    "todo.added": (("todo", "id:todo", R), ("slice", "id:slice", O), ("text", "text", R), ("remind", "date", O)),
    "todo.closed": (("todo", "id:todo", R), ("why", "text", R)),
    # The reverse of todo.closed, so a hand tick on a todo can be undone (2.0.0-alpha.12; added without a v bump).
    "todo.reopened": (("todo", "id:todo", R),),
    # 6. Designs and stages.
    "design.opened": (("design", "id:design", R), ("slice", "id:slice", R), ("topic", "text", R)),
    "stage.defined": (("stage", "id:stage", R), ("design", "id:design", R), ("label", "text", R),
                      ("reads", "ids:decision", R)),
    "stage.changed": (("stage", "id:stage", R), ("reads", "ids:decision", R)),
    "stage.settled": (("stage", "id:stage", R),),
}
KEYS = {kind: tuple(key for key, _shape, _req in fields) for kind, fields in TYPES.items()}
# The data key that holds the item a type creates, and its kind. The append command fills it when it is left out.
CREATES = {
    "branch.created": ("branch", "branch"),
    "pr.opened": ("pr", "pr"),
    "task.created": ("task", "task"),
    "slice.created": ("slice", "slice"),
    "question.opened": ("question", "question"),
    "approval.requested": ("approval", "approval"),
    "claim.taken": ("claim", "claim"),
    "todo.added": ("todo", "todo"),
    "design.opened": ("design", "design"),
    "stage.defined": ("stage", "stage"),
}
LIST_SHAPES = ("ids:", "refs")


def shape_of(kind: str, key: str) -> str | None:
    for name, shape, _req in TYPES.get(kind, ()):
        if name == key:
            return shape
    return None


def validate(kind: str, data: dict, fail) -> dict:
    """Clean data for one of the types above, keys in table order. ``fail`` raises."""
    out = {}
    for key, shape, required in TYPES[kind]:
        if key not in data:
            if required:
                fail(f"missing data field {key}.")
            continue
        out[key] = _check(key, shape, data[key], fail)
    if kind == "task.changed" and "after_tasks" not in out and "links" not in out:
        fail("task.changed needs after_tasks or links. A new label is item.renamed.")
    return out


def _check(key: str, shape: str, value: object, fail) -> object:
    if shape.startswith("id:"):
        if not ids.is_id(value, shape[3:]):
            fail(f"{key} must be a {shape[3:]} id like {shape[3:]}_<ULID>.")
        return value
    if shape == "ref:any":
        if not ids.is_ref(value):
            fail(f"{key} must be an item id.")
        return value
    if shape.startswith("ids:"):
        kind = shape[4:]
        if not isinstance(value, list):
            fail(f"{key} must be a list.")
        for item in value:
            if not (ids.is_ref(item, kind) if kind == "decision" else ids.is_id(item, kind)):
                fail(f"{key} must list {kind} ids.")
        if len(set(value)) != len(value):
            fail(f"{key} repeats an id.")
        return list(value)
    if shape == "refs":
        if not isinstance(value, list) or any(not ids.is_ref(item) for item in value):
            fail(f"{key} must list item ids.")
        return list(value)
    if shape == "text":
        if not isinstance(value, str) or not value.strip() or "\n" in value or "\r" in value or "\x00" in value:
            fail(f"{key} must be a single-line string.")
        if len(value) > 8000:
            fail(f"{key} is too long.")
        return value
    if shape == "name":
        if not isinstance(value, str) or not BRANCH_NAME.fullmatch(value) or ".." in value:
            fail(f"{key} must be a branch name.")
        return value
    if shape == "slug":
        if not isinstance(value, str) or not SLUG.fullmatch(value):
            fail(f"{key} must be a slug like feed-intake.")
        return value
    if shape == "number":
        if type(value) is not int or value < 1:
            fail(f"{key} must be a whole number above 0.")
        return value
    if shape == "commit":
        if not isinstance(value, str) or not COMMIT.fullmatch(value):
            fail(f"{key} must be a commit hash.")
        return value
    if shape == "utc":
        if not isinstance(value, str) or not UTC.fullmatch(value):
            fail(f"{key} must be a time in UTC with Z, like 2026-12-09T00:50:00Z.")
        try:
            datetime.fromisoformat(value[:-1])
        except ValueError:
            fail(f"{key} must be a time in UTC with Z, like 2026-12-09T00:50:00Z.")
        return value
    if shape == "date":
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            fail(f"{key} must be YYYY-MM-DD.")
        try:
            datetime.fromisoformat(value)
        except ValueError:
            fail(f"{key} must be YYYY-MM-DD.")
        return value
    if shape == "seen":
        if value not in SEEN:
            fail("seen must be git, host, walk, or user.")
        return value
    if shape == "result":
        if value not in RESULTS:
            fail("result must be verified, failed, or unverified.")
        return value
    if shape == "task-or-null":
        if value is not None and not ids.is_id(value, "task"):
            fail(f"{key} must be a task id or null.")
        return value
    raise AssertionError(shape)
