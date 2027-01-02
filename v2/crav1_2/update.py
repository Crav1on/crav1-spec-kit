"""The kit upkeep words (2.0.0-alpha.43, C143 to C146): update-kit, add-vendor, remove-vendor and the flags.

Engine word ``update kit [to-version <v>] [yes] | add-vendor codex [yes] | remove-vendor codex [yes] | flags |
flag-on <flag> [yes] | flag-off <flag> [yes]``. Without ``yes`` each one shows what it would do and writes nothing.

- ``update-kit [to-version <v>]`` (C143, C144) reruns ``install.py`` from a release tag at user level: it lists the
  ``v2.0.0-*`` tags of the source the install record names (the kit checkout's origin), takes the newest or the one
  asked for, clones that tag into a temporary folder outside every project, and runs its ``install.py``. The
  vendors of the previous install stay. After the same yes it writes ``version_pin`` into the project's
  ``settings.json`` (not committed). It never fetches into, commits or pushes the project.
- A pin that differs from the engine that runs is warned about here and in the walk skill's ``ready-check``.
- ``add-vendor codex`` and ``remove-vendor codex`` (C145) install again with Codex added or removed: Codex gets the
  skills at user level with ``$``-prefixed commands until the swap-over (decision 25). From the kit repo the local
  kit is the source; at user level, the tag of the installed version.
- ``list-flags``, ``flag-on <flag>`` and ``flag-off <flag>`` (C146) keep the early-access flags you turn on in the
  personal settings key ``flags`` (``settings.local.json``). The 1.x ``kit2`` flag is not touched here (C147).
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

from crav1_2 import cards, names
from crav1_2 import words as wt
from crav1_2.errors import EngineError
from crav1_2.version import ENGINE, version_key

TAG_PREFIX = "v"
RELEASES = re.compile(r"^v(2\.0\.0-[0-9A-Za-z.-]+|2\.\d+\.\d+)$")
VENDOR_WORDS = ("add-vendor", "remove-vendor")
FLAG_WORDS = ("flag-on", "flag-off")
USAGE = ("update kit [to-version <v>] [yes] | add-vendor codex [yes] | remove-vendor codex [yes] | flags | "
         "flag-on <flag> [yes] | flag-off <flag> [yes]")


def _git(*args: str, cwd: Path | None = None, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout, check=False,
                          stdin=subprocess.DEVNULL)


def record(home: Path) -> dict | None:
    """The user-level install record, or None when kit 2.0 is not installed."""
    path = home / names.INSTALL_RECORD
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise EngineError(f"Refused: ~/{names.INSTALL_RECORD} is not readable; install the kit again.") from exc
    return data if isinstance(data, dict) else None


def release_tags(source: str) -> list[str]:
    """The release versions the source has as tags, oldest first (``v2.0.0-alpha.43`` gives ``2.0.0-alpha.43``)."""
    done = _git("ls-remote", "--tags", "--refs", source)
    if done.returncode != 0:
        raise EngineError(f"Refused: the kit source did not list its tags ({done.stderr.strip() or 'no answer'}).")
    found = []
    for line in done.stdout.splitlines():
        name = line.rsplit("refs/tags/", 1)[-1].strip()
        match = RELEASES.match(name)
        if match and version_key(match.group(1)) is not None:
            found.append(match.group(1))
    return sorted(set(found), key=version_key)


def fetch(source: str, version: str, into: Path) -> Path:
    """Clone the release tag into ``into`` (a temporary folder outside every project) and return its kit folder."""
    target = into / "kit"
    args = ["clone", "--quiet", "--branch", TAG_PREFIX + version]
    if "://" in source:
        args += ["--depth", "1"]
    done = _git(*args, source, str(target))
    if done.returncode != 0:
        raise EngineError(f"Refused: the tag {TAG_PREFIX}{version} could not be fetched "
                          f"({done.stderr.strip() or 'no answer'}). Nothing was installed.")
    # A tag from 2.0.0 keeps the installer at the root, an earlier one in v2/ (2.0.0-alpha.48): root first.
    kit = names.kit_engine_dir(target)
    if kit is None:
        raise EngineError(f"Refused: the tag {TAG_PREFIX}{version} has no {names.KIT_INSTALLER} (at the root or in "
                          f"{names.KIT_ENGINE_DIRS[-1]}/). Nothing was installed.")
    return kit


def run_install(kit: Path, home: Path, *words: str) -> dict:
    """Run one kit's install.py at user level, in ``home``; its JSON answer, or a refusal with its words."""
    # The engine's own interpreter, with -X utf8 and PYTHONUTF8=1, as every kit script in a run (C005).
    from crav1_2.run_rules import script_command, script_env  # noqa: PLC0415

    done = subprocess.run(script_command(kit / "install.py", "--home", str(home), *words), env=script_env(),
                          capture_output=True, text=True, timeout=600, check=False, stdin=subprocess.DEVNULL)
    if done.returncode != 0:
        raise EngineError((done.stderr.strip() or "Refused: install did not run.").splitlines()[-1])
    return json.loads(done.stdout)


def _local_kit() -> Path | None:
    """The kit folder this engine runs from, when it is a kit checkout (v2/ with install.py and the skills)."""
    from crav1_2.help_ask import kit_root  # noqa: PLC0415

    root = kit_root()
    return root if (root / "install.py").is_file() and (root / "skills").is_dir() else None


def _project(repo: Path) -> bool:
    return (repo / names.PROJECT_DIR).is_dir()


def pin_warning(repo: Path, engine: str = ENGINE) -> str | None:
    """One line when the project pins a kit version that is not the engine that runs (C144), else None."""
    from crav1_2 import settings  # noqa: PLC0415

    try:
        pin = settings.effective(repo).get("version_pin") if _project(repo) else None
    except EngineError:
        return None
    if not pin or pin == engine:
        return None
    return (f"This project pins kit {pin}, but kit {engine} runs here. Run "
            f"`{wt.command('misc', 'update-kit')} to-version {pin}`, or update to {engine} and pin that")


def _source(home: Path, found: dict | None) -> str:
    source = (found or {}).get("source")
    if not isinstance(source, str) or not source:
        raise EngineError("Refused: the install record names no kit source to fetch a release from. Install once "
                          f"from a kit checkout (`python {names.KIT_INSTALLER} install` in its engine folder), then "
                          "update.")
    return source


def install_card(target: str, project: bool) -> str:
    """The update card: what each answer does and where it lands, in outcome words (C003)."""
    pin = f" and pins this project to it in {names.PROJECT_DIR}/settings.json, not committed" if project else ""
    return (f"Card: Install kit {target}?\n"
            f"- **Yes, install at user level (Recommended)** (`yes`): installs kit {target} at user level from its "
            f"release tag, keeping your vendors{pin}. Why: it is the version named above.\n"
            "- **Not now** (`not-now`): nothing is installed and nothing is written.")


def update_kit(repo: Path, home: Path, words: list[str]) -> dict:
    """``update kit [to-version <v>] [yes]``."""
    from crav1_2 import settings  # noqa: PLC0415

    words = list(words)
    yes = words[-1:] == ["yes"]
    words = words[:-1] if yes else words
    wanted = None
    if words[:1] == ["to-version"] and len(words) == 2:
        wanted = words[1].removeprefix(TAG_PREFIX)
        if version_key(wanted) is None:
            raise EngineError(f"Refused: {words[1]} is not a kit version like 2.0.0-alpha.43.")
    elif words:
        raise EngineError("Refused: update-kit takes to-version <version>, then optional yes.")
    found = record(home)
    source = _source(home, found)
    tags = release_tags(source)
    if not tags:
        raise EngineError("Refused: the kit source has no v2.0.0 release tag yet.")
    target = wanted or tags[-1]
    if target not in tags:
        raise EngineError(f"Refused: there is no release tag {TAG_PREFIX}{target}. Newest: {tags[-1]}.")
    project = _project(repo)
    pin = settings.effective(repo).get("version_pin") if project else None
    lines = [f"Installed: {(found or {}).get('version') or 'nothing yet'}. Engine running: {ENGINE}."]
    warning = pin_warning(repo)
    if pin and pin != target:
        lines.append(f"Warning: this project pins kit {pin}; the update installs {target} and moves the pin to it.")
    elif warning:
        lines.append(f"Warning: {warning}.")
    installed = (found or {}).get("version")
    if not yes and installed == target and (not project or pin == target):
        # Never ask what the files settle (C003): the install record and the pin already say this version.
        where = "the install record" + (f" and version_pin in {names.PROJECT_DIR}/settings.json" if project else "")
        lines.append(cards.settled_line(f"kit {target} is already installed" + (" and pinned here" if project else ""),
                                        where))
        return {"wrote": False, "target": target, "pin": pin, "tags": tags, "settled": True,
                "text": "\n".join(lines) + "\n", "ending": "Run next: nothing needed now.\n"}
    if not wanted:
        # An obvious default is picked and stated, not asked (C003).
        lines.append(cards.default_line(target, "version", "the newest release tag"))
    if not yes:
        what = (f"Would install kit {target} at user level from the tag {TAG_PREFIX}{target}, keeping the vendors "
                "you have" + (f", then set version_pin to {target} in {names.PROJECT_DIR}/settings.json (not "
                              "committed)" if project else "") + ". Nothing in this project is fetched, committed "
                "or pushed. Wrote nothing.")
        ending = ("Run next:\nSay yes to do exactly this; the skill adds yes to the same words:\n"
                  f"`{wt.command('misc', 'update-kit')}" + (f" to-version {wanted}" if wanted else "") + "`\n")
        return {"wrote": False, "target": target, "pin": pin, "tags": tags, "text": "\n".join(lines + [what, "", install_card(target, project)]) + "\n",
                "ending": ending}
    with tempfile.TemporaryDirectory(prefix=names.TEMP_PREFIX + "update-") as scratch:
        kit = fetch(source, target, Path(scratch))
        result = run_install(kit, home, "install")
    wrote: list[str] = []
    if project:
        settings.write(repo, {**settings.read(repo), "version_pin": target})
        wrote.append(f"{names.PROJECT_DIR}/settings.json")
    lines.append(f"Installed kit {target} at user level ({len(result.get('files') or [])} files; vendors "
                 f"{', '.join(result.get('vendors') or [])})." + (f" Set version_pin to {target}; not committed."
                                                                  if project else ""))
    return {"wrote": wrote, "target": target, "installed": result.get("version"), "vendors": result.get("vendors"),
            "text": "\n".join(lines) + "\n", "ending": "Run next: nothing needed now.\n"}


def vendor_word(home: Path, word: str, words: list[str]) -> dict:
    """``add-vendor codex [yes]`` and ``remove-vendor codex [yes]``."""
    if words not in (["codex"], ["codex", "yes"]):
        raise EngineError(f"Refused: {word} takes codex, then optional yes. Claude Code and Cursor are always "
                          "installed.")
    yes = words[-1] == "yes"
    local = _local_kit()

    def run(kit: Path) -> dict:
        return run_install(kit, home, word, "codex", *([] if yes else ["dry-run"]))

    if local is not None:
        out = run(local)
    else:
        found = record(home)
        if found is None:
            raise EngineError("Refused: kit 2.0 is not installed.")
        with tempfile.TemporaryDirectory(prefix=names.TEMP_PREFIX + "vendor-") as scratch:
            out = run(fetch(_source(home, found), str(found.get("version")), Path(scratch)))
    commands = [names.CODEX_COMMAND_PREFIX + name for name in wt.shipped()]
    adding = word == "add-vendor"
    if not yes:
        text = (f"Would {'add' if adding else 'remove'} Codex at user level (~/{names.CODEX_SKILLS}/)"
                + (f"; its commands start with {names.CODEX_COMMAND_PREFIX}: " + ", ".join(f"`{c}`" for c in commands)
                   if adding else "") + ". Wrote nothing.")
        return {"wrote": False, "vendors": out.get("vendors"), "commands": commands if adding else [],
                "text": text + "\n", "ending": "Run next:\nSay yes to do exactly this; the skill adds yes to the same "
                                               f"words:\n`{wt.command('misc', word)} codex`\n"}
    text = (f"{'Added' if adding else 'Removed'} Codex at user level. Vendors: {', '.join(out.get('vendors') or [])}."
            + (" Commands: " + ", ".join(f"`{c}`" for c in commands) + "." if adding else ""))
    return {"wrote": True, "vendors": out.get("vendors"), "commands": commands if adding else [],
            "text": text + "\n", "ending": "Run next: nothing needed now.\n"}


def flags_word(repo: Path, word: str, words: list[str]) -> dict:
    """``flags`` lists the flags you turned on; ``flag-on <flag> [yes]`` and ``flag-off <flag> [yes]`` set one."""
    from crav1_2 import settings  # noqa: PLC0415
    from crav1_2.repo import require_init  # noqa: PLC0415

    require_init(repo)
    current = settings.read_local(repo)
    on = list(current.get("flags") or [])
    if word == "flags":
        if words:
            raise EngineError("Refused: list-flags takes no other words.")
        text = ("Early-access flags on for you in this project: " + (", ".join(f"`{f}`" for f in on) or "none")
                + f". They are personal, in {names.PROJECT_DIR}/settings.local.json. Wrote nothing.")
        return {"wrote": False, "flags": on, "text": text + "\n"}
    if len(words) not in (1, 2) or words[1:] not in ([], ["yes"]) or not settings._word(words[0]):
        raise EngineError(f"Refused: {word} takes one flag, a hyphenated word, then optional yes.")
    flag = words[0]
    if flag == names.LEGACY_1X_KIT2_FLAG:
        raise EngineError(f"Refused: {flag} is the 1.x flag that installs kit 2.0; 1.x keeps it, and 2.0 does not "
                          "set it.")
    after = sorted(set(on) | {flag}) if word == "flag-on" else sorted(set(on) - {flag})
    if after == sorted(on):
        # Never ask what the files settle (C003): one line, and no yes is asked.
        return {"wrote": False, "flags": on, "settled": True,
                "text": cards.settled_line(f"the flag {flag} is already {word[5:]} for you",
                                           f"{names.PROJECT_DIR}/settings.local.json") + " Wrote nothing.\n"}
    if words[1:] != ["yes"]:
        return {"wrote": False, "flags": on,
                "text": f"Would turn the flag {flag} {word[5:]} for you in {names.PROJECT_DIR}/settings.local.json "
                        "(personal, git-ignored). Wrote nothing.\n",
                "ending": "Run next:\nSay yes to do exactly this; the skill adds yes to the same words:\n"
                          f"`{wt.command('misc', word)} {flag}`\n"}
    rest = {key: value for key, value in current.items() if key != "flags"}
    settings.write_local(repo, {**rest, **({"flags": after} if after else {})})
    return {"wrote": [f"{names.PROJECT_DIR}/settings.local.json"], "flags": after,
            "text": f"Turned the flag {flag} {word[5:]} for you. Not committed.\n"}


def update_word(repo: Path, args: list[str], home: Path | None = None) -> dict:
    """``update ...``: the misc skill's upkeep words."""
    home = home or Path.home()
    if not args:
        raise EngineError(f"Refused: update takes {USAGE}.")
    word, rest = args[0], args[1:]
    if word == "kit":
        return update_kit(repo, home, rest)
    if word in VENDOR_WORDS:
        return vendor_word(home, word, rest)
    if word == "flags" or word in FLAG_WORDS:
        return flags_word(repo, word, rest)
    raise EngineError(f"Refused: update takes {USAGE}.")
