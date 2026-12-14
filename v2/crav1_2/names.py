"""Every kit 2.0 name in one place (2.0.0-alpha.21).

The project folder, the skill prefix, the engine package, the user-level
install paths, and the rename table for the later swap-over live here. Other
modules read them from this module, directly or through ``crav1_2.paths``;
``scripts/kit-lint.py`` fails when engine code or ``v2/install.py`` spells an
old name anywhere else.

This release renames nothing: the names below are the names in use today.

Test-only override: ``CRAV1_2_PROJECT_DIR_FOR_TESTS`` sets the project folder
name (and the user-level folder, which shares it) for a test run, for example
``.kit-scratch``. No skill sets it and no user should; it exists so the test
suite can prove that nothing spells the folder outside this module.
"""

from __future__ import annotations

import os
import re

DEFAULT_PROJECT_DIR = ".crav1-2"
TEST_OVERRIDE = "CRAV1_2_PROJECT_DIR_FOR_TESTS"
_FOLDER = re.compile(r"^\.[a-z0-9][a-z0-9-]*$")
# Names the override may never take: the 1.x folder and the host folders the path guard refuses.
_REFUSED = {".crav1", ".cursor", ".claude", ".git", ".github", ".agents"}


def _project_dir() -> str:
    value = os.environ.get(TEST_OVERRIDE, "")
    if not value:
        return DEFAULT_PROJECT_DIR
    if not _FOLDER.fullmatch(value) or value in _REFUSED:
        raise ValueError(f"{TEST_OVERRIDE}={value!r} is not a usable test folder name (for example .kit-scratch).")
    return value


# The project folder: event log, engine stamp, sessions, settings.
PROJECT_DIR = _project_dir()
# The user-level folder under your home: the installed engine and the install record. Same name as the project folder.
USER_DIR = PROJECT_DIR
# Skill folders, agent files, and command words start with this (`/crav1-2-<x>`).
SKILL_PREFIX = "crav1-2-"
COMMAND_PREFIX = "/" + SKILL_PREFIX
# The Cursor plugin id and the plugin folder name.
PLUGIN_ID = "crav1-2"
# The start of the engine's own temporary folder names.
TEMP_PREFIX = PLUGIN_ID + "-"
# The engine's Python package (decision C: it keeps this name through the swap-over).
ENGINE_PACKAGE = "crav1_2"
# The token skill and agent text uses where it must name the project folder; install fills it.
PROJECT_DIR_TOKEN = "{{PROJECT_DIR}}"

# User-level install paths, relative to your home folder.
CURSOR_PLUGIN = f".cursor/plugins/local/{PLUGIN_ID}"
CLAUDE_SKILLS = ".claude/skills"
CLAUDE_AGENTS = ".claude/agents"
ENGINE_HOME = f"{USER_DIR}/engine"
INSTALL_RECORD = f"{USER_DIR}/installed.json"


def command(skill: str) -> str:
    """The command word for one skill, ``/crav1-2-<skill>``."""
    return COMMAND_PREFIX + skill


def fill(text: str) -> str:
    """Skill or agent text with every project-folder token replaced by the folder name."""
    return text.replace(PROJECT_DIR_TOKEN, PROJECT_DIR)


# The swap-over rename table: (what, old, new). The swap-over script reads it; nothing here applies it.
# Decision C: the Python package crav1_2 is not renamed.
NEW_PROJECT_DIR = ".crav1"
NEW_SKILL_PREFIX = "crav1-"
NEW_PLUGIN_ID = "crav1"
RENAMES = (
    ("project folder", PROJECT_DIR + "/", NEW_PROJECT_DIR + "/"),
    ("command word", COMMAND_PREFIX + "<x>", "/" + NEW_SKILL_PREFIX + "<x>"),
    ("skill prefix", SKILL_PREFIX, NEW_SKILL_PREFIX),
    ("plugin id", PLUGIN_ID, NEW_PLUGIN_ID),
    ("engine package", ENGINE_PACKAGE, ENGINE_PACKAGE),
)
