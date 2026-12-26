"""The project's one settings file (2.0.0-alpha.26).

``{PROJECT_DIR}/settings.json`` is committed, sorted JSON shared by everyone on the project.
``{PROJECT_DIR}/settings.local.json`` is git-ignored and holds personal keys only. Keys:

- ``ip_allow``, ``ip_redact``: the IP allow list and redact list (2.0.0-alpha.17), lists of addresses and ranges in
  network form.
- ``version_pin``: a kit version (one ``version.version_key`` accepts), or null.
- ``commit_style``: a hyphenated word; the default is ``house`` (alpha.28 reads it). Personal: it may also be set in
  the local file, which then wins.
- ``chain``: an object whose ``method`` must be ``merge``.
- ``flags`` (2.0.0-alpha.43, C146): the early-access flags a person turned on, a sorted list of hyphenated words.
  Personal and local only: it is refused in the shared file.
- ``data_policy`` (2.0.0-alpha.29, decision 6): ``on`` or ``off``, shared, default ``on``. On, add-to-sot removes
  phone numbers and mail addresses from what it writes. ``settings data-policy on|off [yes]`` sets it.
- ``boards`` (2.0.0-alpha.45, C119): where work items go on Azure Boards, shared: ``area``, ``iteration`` and
  ``child_type`` (the work item type a task becomes), each one line. ``boards where ... yes`` sets it.
- ``claim_max_age`` (C095): a whole number of days from 1 to 365, shared, default 3. A claim held longer gets the
  old-claim warning in ``claim list`` and the ready check; it is never cleared on its own (1.x ``Claim max age:``).

An unknown key is refused with the key named. Only personal keys may be in the local file; any other key there is
refused. Every read goes through ``read``/``effective`` and every write through ``paths.guarded_write``, which asks
``problem`` first. The engine never commits either file.

The file was ``crav1-kit-settings.json`` up to 2.0.0-alpha.25. There is no silent read of the old name: with only
the old file present every reader stops with one line naming ``settings move``, and ``settings move yes`` reads it
once, writes ``settings.json``, checks it reads back the same, and only then removes the old file.
"""

from __future__ import annotations

import json
from pathlib import Path

from crav1_2.errors import EngineError
from crav1_2.paths import OLD_SETTINGS, SETTINGS, SETTINGS_LOCAL, guarded_settings_retire, guarded_write
from crav1_2.version import version_key

IP_KEYS = ("ip_allow", "ip_redact")
KEYS = ("boards", "chain", "claim_max_age", "commit_style", "data_policy", "flags", "ip_allow", "ip_redact",
        "version_pin")
# Where work items go on Azure Boards (2.0.0-alpha.45, C119): shared, set by boards where after a yes. The
# organisation and project come from the client repo record, never from here.
BOARDS_KEYS = ("area", "child_type", "done_state", "iteration")
# The keys a person may set for themselves in the git-ignored local file. flags (2.0.0-alpha.43, C146) is personal
# only: the early-access flags you turned on, kept in the local file.
PERSONAL = ("commit_style", "flags")
LOCAL_ONLY = ("flags",)
DEFAULTS = {"boards": {}, "chain": {"method": "merge"}, "claim_max_age": 3, "commit_style": "house", "data_policy": "on", "flags": [], "ip_allow": [],
            "ip_redact": [], "version_pin": None}
# The data policy (2.0.0-alpha.29, decision 6): on removes phone numbers and mail addresses from what add-to-sot
# writes. Shared by the team; on by default.
DATA_POLICY = ("on", "off")
POLICY_WORD = "settings data-policy"
CHAIN_METHODS = ("merge",)
MOVE = "settings move"


def _word(value: object) -> bool:
    import re  # noqa: PLC0415

    return isinstance(value, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value) is not None


def parse(text: str, *, local: bool = False) -> dict:
    """The keys the text sets, checked. A problem raises ValueError with words for the refusal.

    The team file always gives both IP lists (empty when left out); every other key only when it is set.
    """
    from crav1_2.redact import parse_entry  # noqa: PLC0415  the address rules live with the redaction

    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"is not valid JSON ({getattr(exc, 'msg', exc)}).") from exc
    if not isinstance(data, dict):
        raise ValueError("is not a JSON object.")
    for key in sorted(data):
        if key not in KEYS:
            raise ValueError(f"has an unknown key {key}. Keys: {', '.join(KEYS)}.")
        if local and key not in PERSONAL:
            raise ValueError(f"has {key}, which is not a personal key. The local file takes only "
                             f"{', '.join(PERSONAL)}; {key} goes in {SETTINGS}.")
        if not local and key in LOCAL_ONLY:
            raise ValueError(f"has {key}, which is personal. It goes in {SETTINGS_LOCAL}, never in the shared file.")
    out: dict = {}
    for key in IP_KEYS:
        if local and key not in data:
            continue
        items = data.get(key, [])
        if not isinstance(items, list):
            raise ValueError(f"has {key} that is not a list of addresses and ranges.")
        for item in items:
            if parse_entry(item) is None:
                raise ValueError(f"has {item!r} in {key}, which is not an address or a range in network form.")
        out[key] = list(items)
    if "version_pin" in data:
        pin = data["version_pin"]
        if pin is not None and version_key(pin) is None:
            raise ValueError(f"has version_pin {pin!r}, which is not a kit version like 2.0.0-alpha.26 (or null).")
        out["version_pin"] = pin
    if "data_policy" in data:
        if data["data_policy"] not in DATA_POLICY:
            raise ValueError(f"has data_policy {data['data_policy']!r}; it is on or off.")
        out["data_policy"] = data["data_policy"]
    if "claim_max_age" in data:
        days = data["claim_max_age"]
        if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 365:
            raise ValueError(f"has claim_max_age {days!r}; it is a whole number of days from 1 to 365.")
        out["claim_max_age"] = days
    if "commit_style" in data:
        if not _word(data["commit_style"]):
            raise ValueError("has commit_style that is not one hyphenated word, like house.")
        out["commit_style"] = data["commit_style"]
    if "flags" in data:
        flags = data["flags"]
        if not isinstance(flags, list) or any(not _word(flag) for flag in flags) or len(set(flags)) != len(flags):
            raise ValueError("has flags that is not a list of distinct hyphenated words, like early-words.")
        out["flags"] = sorted(flags)
    if "boards" in data:
        boards = data["boards"]
        if not isinstance(boards, dict) or set(boards) - set(BOARDS_KEYS):
            raise ValueError(f"has boards that is not an object of {', '.join(BOARDS_KEYS)}.")
        for key, value in boards.items():
            if not isinstance(value, str) or not value.strip() or "\n" in value or len(value) > 400:
                raise ValueError(f"has boards {key} that is not one line of text.")
        out["boards"] = dict(sorted(boards.items()))
    if "chain" in data:
        chain = data["chain"]
        if not isinstance(chain, dict) or set(chain) != {"method"}:
            raise ValueError('has chain that is not {"method": "merge"}.')
        if chain["method"] not in CHAIN_METHODS:
            raise ValueError(f"has chain method {chain['method']!r}; the chain merges only with a merge commit "
                             '("merge").')
        out["chain"] = {"method": chain["method"]}
    return out


def problem(text: str, *, local: bool = False) -> str | None:
    try:
        parse(text, local=local)
    except ValueError as exc:
        return str(exc)
    return None


def to_bytes(stored: dict) -> bytes:
    """Sorted keys, the IP lists sorted and one entry per line, UTF-8, LF, one trailing newline."""
    data = {key: value for key, value in stored.items() if key in KEYS}
    for key in IP_KEYS:
        data[key] = sorted(set(stored.get(key) or []))
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def _old_only(repo: Path) -> None:
    if (Path(repo) / OLD_SETTINGS).is_file() and not (Path(repo) / SETTINGS).is_file():
        raise EngineError(f"Refused: the settings file is now {SETTINGS}; move {OLD_SETTINGS} once with `{MOVE}`.")


def _read_file(repo: Path, rel: str, *, local: bool) -> dict | None:
    path = Path(repo) / rel
    if not path.is_file():
        return None
    try:
        text = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise EngineError(f"Refused: {rel} is not UTF-8 text. Restore it from git; the engine never "
                          "overwrites it.") from exc
    try:
        return parse(text, local=local)
    except ValueError as exc:
        raise EngineError(f"Refused: {rel} {exc} Restore it from git or fix it; the engine never "
                          "overwrites it.") from exc


def read(repo: Path) -> dict:
    """The team file's keys as stored, with both IP lists (empty when the file is missing). A file the engine cannot
    read is refused, never overwritten; only the old file present stops with the move word."""
    _old_only(repo)
    stored = _read_file(repo, SETTINGS, local=False)
    return stored if stored is not None else {key: [] for key in IP_KEYS}


def read_local(repo: Path) -> dict:
    """The personal keys from the git-ignored local file; empty when there is none."""
    return _read_file(repo, SETTINGS_LOCAL, local=True) or {}


def effective(repo: Path) -> dict:
    """Every key: the default, then the team file, then (personal keys only) the local file."""
    return {**DEFAULTS, **read(repo), **read_local(repo)}


def commit_style(repo: Path) -> str:
    return effective(repo)["commit_style"]


def data_policy_on(repo: Path) -> bool:
    """True unless the team settings turn the data policy off (2.0.0-alpha.29: on by default)."""
    return effective(repo)["data_policy"] == "on"


def _data_policy_word(repo: Path, args: list[str]) -> dict:
    """``settings data-policy on|off [yes]``: preview, or set the shared key after the yes."""
    if len(args) not in (1, 2) or args[0] not in DATA_POLICY or args[1:] not in ([], ["yes"]):
        raise EngineError("Refused: settings data-policy takes on or off, then optional yes.")
    value = args[0]
    stored = read(repo)
    if stored.get("data_policy", DEFAULTS["data_policy"]) == value and (value == "on" or "data_policy" in stored):
        return {"wrote": False, "data_policy": value, "text": f"The data policy is already {value}. Wrote nothing.\n"}
    what = ("Phone numbers and mail addresses will be kept as written in later captures" if value == "off"
            else "Phone numbers and mail addresses will be removed from later captures")
    if args[1:] != ["yes"]:
        from crav1_2.claims import run_next  # noqa: PLC0415  the engine's one ending shape

        return {"wrote": False, "data_policy": value,
                "text": f"Would set data_policy to {value} in {SETTINGS}. {what}. Nothing is committed. "
                        "Wrote nothing.\n",
                "ending": run_next([("Say yes to do exactly this; the skill adds yes to the same words:",
                                     f"{POLICY_WORD} {value}")])}
    write(repo, {**stored, "data_policy": value})
    return {"wrote": [SETTINGS], "data_policy": value,
            "text": f"Set data_policy to {value} in {SETTINGS}. {what}. Not committed.\n"}


def load_ip_lists(repo: Path):
    """The project's allow list and redact list as networks, from the team settings file."""
    from crav1_2.redact import IpLists, parse_entry  # noqa: PLC0415

    stored = read(repo)
    return IpLists(allow=tuple(parse_entry(item) for item in stored["ip_allow"]),
                   redact=tuple(parse_entry(item) for item in stored["ip_redact"]))


def write(repo: Path, stored: dict) -> None:
    guarded_write(repo, SETTINGS, to_bytes(stored))


def local_to_bytes(stored: dict) -> bytes:
    """The personal file: only the personal keys it sets, sorted, UTF-8, LF, one trailing newline."""
    data = {key: value for key, value in stored.items() if key in PERSONAL}
    return (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def write_local(repo: Path, stored: dict) -> None:
    guarded_write(repo, SETTINGS_LOCAL, local_to_bytes(stored))


# The one-time move ----------------------------------------------------------------------------------------------


def _old_lists(repo: Path) -> dict:
    """The old file's two lists, read once by the move. It held only ip_allow and ip_redact."""
    path = Path(repo) / OLD_SETTINGS
    try:
        text = path.read_bytes().decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise EngineError(f"Refused: {OLD_SETTINGS} is not UTF-8 text. Restore it from git; nothing was "
                          "moved.") from exc
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise EngineError(f"Refused: {OLD_SETTINGS} is not valid JSON; nothing was moved.") from exc
    if not isinstance(data, dict) or set(data) - set(IP_KEYS):
        raise EngineError(f"Refused: {OLD_SETTINGS} holds keys other than {', '.join(IP_KEYS)}; nothing was moved.")
    try:
        return parse(text)
    except ValueError as exc:
        raise EngineError(f"Refused: {OLD_SETTINGS} {exc} Nothing was moved.") from exc


def _same(a: dict, b: dict) -> bool:
    return all(sorted(set(a.get(key) or [])) == sorted(set(b.get(key) or [])) for key in IP_KEYS)


def settings_word(repo: Path, args: list[str]) -> dict:
    """``settings move [yes]``: preview, or the one-time move of the old settings file. ``settings data-policy
    on|off [yes]`` (2.0.0-alpha.29) sets the shared data policy."""
    if args and args[0] == "data-policy":
        return _data_policy_word(repo, args[1:])
    if not args or args[0] != "move" or args[1:] not in ([], ["yes"]):
        raise EngineError("Refused: settings takes move or data-policy, then optional yes.")
    yes = args[1:] == ["yes"]
    old = Path(repo) / OLD_SETTINGS
    new = Path(repo) / SETTINGS
    if not old.is_file():
        return {"wrote": False, "moved": False,
                "text": f"Nothing to move: there is no {OLD_SETTINGS}. The settings file is {SETTINGS}.\n"}
    lists = _old_lists(repo)
    counts = ", ".join(f"{len(lists[key])} in {key}" for key in IP_KEYS)
    if new.is_file():
        current = _read_file(repo, SETTINGS, local=False) or {}
        if not _same(current, lists):
            raise EngineError(f"Refused: both {OLD_SETTINGS} and {SETTINGS} exist and their IP lists differ. Copy "
                              f"what you need into {SETTINGS}, remove {OLD_SETTINGS} by hand, and run again.")
        target = current
        what = f"{SETTINGS} already holds the same lists ({counts}); remove {OLD_SETTINGS}"
    else:
        target = {**lists}
        what = f"Write {SETTINGS} with the lists of {OLD_SETTINGS} ({counts}), check it reads back the same, then " \
               f"remove {OLD_SETTINGS}"
    if not yes:
        from crav1_2.claims import run_next  # noqa: PLC0415  the engine's one ending shape

        return {"wrote": False, "moved": False, "lists": lists,
                "text": f"Would: {what}. Nothing is committed. Wrote nothing.\n",
                "ending": run_next([("Say yes to do exactly this; the skill adds yes to the same words:", MOVE)])}
    if not new.is_file():
        write(repo, target)
    back = _read_file(repo, SETTINGS, local=False) or {}
    if not _same(back, lists):
        raise EngineError(f"Refused: {SETTINGS} did not read back the same lists as {OLD_SETTINGS}; the old file "
                          "stays. Compare the two and run again.")
    guarded_settings_retire(repo)
    return {"wrote": [SETTINGS], "moved": True, "lists": lists,
            "text": f"Moved the settings to {SETTINGS} ({counts}) and removed {OLD_SETTINGS}. Not committed.\n"}
