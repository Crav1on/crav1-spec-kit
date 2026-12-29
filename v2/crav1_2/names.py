"""Every kit 2.0 name in one place (2.0.0-alpha.21, content root 2.0.0-alpha.25).

The project folder, the content root and its parts, the read-only 1.x paths,
the skill prefix, the engine package, the user-level install paths, and the
rename table for the later swap-over live here. Other modules read them from
this module, directly or through ``crav1_2.paths``; ``scripts/kit-lint.py``
fails when engine code or ``v2/install.py`` spells an old name anywhere else,
or when engine code, skills, agents or tests spell an old content path.

Test-only overrides: ``CRAV1_2_PROJECT_DIR_FOR_TESTS`` sets the project folder
name (and the user-level folder, which shares it) for a test run, for example
``.kit-scratch``; ``CRAV1_2_CONTENT_ROOT_FOR_TESTS`` sets the content root, for
example ``kit-scratch-content``. No skill sets them and no user should; they
exist so the test suite can prove that nothing spells either folder outside
this module. ``CRAV1_2_DOWNLOADS_FOR_TESTS`` (2.0.0-alpha.44) sets the folder an
export writes its ``.pdf`` and ``.docx`` files to, in place of the Downloads
folder under your home, so no test writes there.
"""

from __future__ import annotations

import os
import re

DEFAULT_PROJECT_DIR = ".crav1-2"
TEST_OVERRIDE = "CRAV1_2_PROJECT_DIR_FOR_TESTS"
_FOLDER = re.compile(r"^\.[a-z0-9][a-z0-9-]*$")
# Names the override may never take: the 1.x folder and the host folders the path guard refuses.
_REFUSED = {".crav1", ".cursor", ".claude", ".git", ".github", ".agents"}

# The content root (2.0.0-alpha.25, Folder Decisions 1-3): every human-readable path the engine reads or writes
# sits in this one visible folder at the project root. Test-only override, same rules as the project folder's.
DEFAULT_CONTENT_ROOT = "crav1"
CONTENT_ROOT_OVERRIDE = "CRAV1_2_CONTENT_ROOT_FOR_TESTS"
_ROOT = re.compile(r"^[a-z0-9][a-z0-9-]*$")
# Names the content-root override may never take: the old content folders and the kit repo's own folders.
_REFUSED_ROOTS = {"docs", "sot", "v2", "scripts", "plugins", "vendors", "maintainer"}


def _project_dir() -> str:
    value = os.environ.get(TEST_OVERRIDE, "")
    if not value:
        return DEFAULT_PROJECT_DIR
    if not _FOLDER.fullmatch(value) or value in _REFUSED:
        raise ValueError(f"{TEST_OVERRIDE}={value!r} is not a usable test folder name (for example .kit-scratch).")
    return value


def _content_root() -> str:
    value = os.environ.get(CONTENT_ROOT_OVERRIDE, "")
    if not value:
        return DEFAULT_CONTENT_ROOT
    if not _ROOT.fullmatch(value) or value in _REFUSED_ROOTS:
        raise ValueError(f"{CONTENT_ROOT_OVERRIDE}={value!r} is not a usable test content root (for example "
                         "kit-scratch-content).")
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
# The token the always-on rule uses where it names the content root (C001); install fills it with the real root.
CONTENT_ROOT_TOKEN = "{{CONTENT_ROOT}}"

# The content root and its four parts (2.0.0-alpha.25). Engine code names a content path through these (or the
# helpers in crav1_2.paths), never by spelling it.
CONTENT_ROOT = _content_root()
# Source of Truth, Markdown only: <YYYY-MM-DD-slug>/ notes with flat redacted copies, system/, ai-notes/, rollups.
SOT_DIR = f"{CONTENT_ROOT}/sot"
SYSTEM_DIR = f"{SOT_DIR}/system"
AI_NOTES_DIR = f"{SOT_DIR}/ai-notes"
# Generated live work-state dashboards.
VIEWS_DIR = f"{CONTENT_ROOT}/views"
# One folder per spec: spec, plan, manual/, adr/, ui/ and the per-spec generated views.
SPECS_DIR = f"{CONTENT_ROOT}/specs"
# The design sandbox: one folder per topic with reviews/ and exports/.
DESIGN_DIR = f"{CONTENT_ROOT}/design"
# The content root's four parts, and nothing else (Folder Decisions 1-3): the folder lint flags any other folder or
# file directly under the content root (``paths.folder_problems``).
CONTENT_PARTS = tuple(rel[len(CONTENT_ROOT) + 1:] for rel in (SOT_DIR, VIEWS_DIR, SPECS_DIR, DESIGN_DIR))
# A guided task's steps file, in its spec folder (2.0.0-alpha.38, C150): manual/<T>.md.
MANUAL_DIR = "manual"
# A host-setup task's scripts, in the code repo (2.0.0-alpha.38, C131, A11 D10): infra/<host>/<slug>/<t>-apply|check.
INFRA_DIRS = {"ado": "infra/ado", "github": "infra/github"}

# Read-only 1.x paths, each spelled once here. The engine never writes them.
# The 1.x promotion lines: nothing reads them since 2.0.0-alpha.30 (release-pr takes promotion.lined from the log);
# kept only for move-from-1x (alpha.43), which imports them.
LEGACY_1X_PROMOTION = "docs/environments/promotion.md"
LEGACY_1X_SOURCES = "docs/sources"  # the 1.x import reads the 1.x source folders (add-to-sot no longer does)
LEGACY_1X_NOTES = "docs/notes"
# Import-only 1.x paths for move-from-1x (2.0.0-alpha.43): read once by the move, which writes their content under the
# content root and then removes them. No other engine code reads them, and there is no runtime path map.
LEGACY_1X_SPECS = "docs/specs"
LEGACY_1X_SYSTEM = "docs/system"
LEGACY_1X_RESEARCH = "docs/research"
LEGACY_1X_ENVIRONMENTS = "docs/environments"
LEGACY_1X_MARKS = f"{LEGACY_1X_ENVIRONMENTS}/marks.md"
LEGACY_1X_DESIGNS = "docs/architecture/designs"
LEGACY_1X_DIR = ".crav1"
LEGACY_1X_KIT = f"{LEGACY_1X_DIR}/kit.json"
LEGACY_1X_FLAGS = f"{LEGACY_1X_DIR}/flags.local.json"
LEGACY_1X_CHAIN = f"{LEGACY_1X_DIR}/chain.json"
# The cutover's parking places (2.0.0-alpha.48, 1.3), import-only: the swap-over renames a 1.x .crav1/ folder (1.x by
# what it holds, never by its name) to this one, move-from-1x extracts from it, and the same commit removes it. The
# install renames a 1.x crav1 Cursor plugin folder the 2.0 plugin would take to the second. Nothing else reads them.
LEGACY_1X_PARKED = ".crav1x"
LEGACY_1X_USER_PARKED = "crav1x"
PARKED_KIT = f"{LEGACY_1X_PARKED}/kit.json"
PARKED_FLAGS = f"{LEGACY_1X_PARKED}/flags.local.json"
PARKED_CHAIN = f"{LEGACY_1X_PARKED}/chain.json"
PARKED_MOVE_FILES = (PARKED_KIT, PARKED_FLAGS, PARKED_CHAIN)
# The 1.x early-access flag that only 1.x reads (C147): the move leaves it out; it goes at 2.0.0.
LEGACY_1X_KIT2_FLAG = "kit2"
# The folders and files the move reads from and removes once their content is in 2.0.
MOVE_FROM = (LEGACY_1X_SPECS, LEGACY_1X_SYSTEM, LEGACY_1X_NOTES, LEGACY_1X_SOURCES, LEGACY_1X_RESEARCH,
             LEGACY_1X_ENVIRONMENTS, LEGACY_1X_DESIGNS)
MOVE_FILES = (LEGACY_1X_KIT, LEGACY_1X_FLAGS, LEGACY_1X_CHAIN)
# Content folders kit 2.0 never writes: the 1.x docs folders and the pre-alpha.25 root sot/ (the path guard refuses).
REFUSED_CONTENT = ("docs/system", "docs/specs", "docs/architecture", "docs/notes", "docs/sources", "sot")
# A path segment the guard refuses anywhere: stored copies sit flat in their note folder (2.0.0-alpha.25).
REFUSED_SEGMENT = "originals"

# User-level install paths, relative to your home folder.
CURSOR_PLUGIN = f".cursor/plugins/local/{PLUGIN_ID}"
CLAUDE_SKILLS = ".claude/skills"
CLAUDE_AGENTS = ".claude/agents"
# The always-on rule (C001): the short standing rules every session loads. Its one source sits in the Cursor plugin's
# rules/ folder in the kit; install writes it into the installed plugin's rules/ folder (Cursor applies it always)
# and, without its front matter, into the user rules folder Claude Code loads in every session. Its full text is a
# kit doc that install copies beside the engine, where ask-kit reads it.
ALWAYS_ON_SOURCE = "cursor-plugin/rules/always-on.mdc"
CURSOR_RULE = f"{CURSOR_PLUGIN}/rules/{PLUGIN_ID}.mdc"
CLAUDE_RULE = f".claude/rules/{PLUGIN_ID}.md"
STANDING_RULES = "docs/standing-rules.md"
# Codex at user level (2.0.0-alpha.43, C145, decision 25): the skills only, with $-prefixed commands until the
# swap-over. Added and removed with add-vendor codex and remove-vendor codex; the install record lists the vendors.
# 2.0.0-alpha.47 (3.17): not confirmed against the current Codex docs (not reachable from the build). The 1.x vendor
# tree uses the project folder .agents/skills/ and the kit's vendor notes name ~/.agents/skills/ at user level, so
# this may change once the docs are read; it stays in this one constant until then.
CODEX_SKILLS = ".codex/skills"
CODEX_COMMAND_PREFIX = "$" + SKILL_PREFIX
VENDORS = ("claude", "cursor", "codex")
DEFAULT_VENDORS = ("claude", "cursor")
ENGINE_HOME = f"{USER_DIR}/engine"
INSTALL_RECORD = f"{USER_DIR}/installed.json"
# Where a kit tree keeps its engine, installer, skills and tests (2.0.0-alpha.48, 1.2), root first: the kit root
# from 2.0.0, the v2/ folder before it. Code that needs the kit layout reads it here and never spells the folder.
KIT_ENGINE_DIRS = ("", "v2")
KIT_INSTALLER = "install.py"


def kit_engine_dir(tree):
    """The folder of a kit tree (a ``pathlib.Path``) that holds the installer: the root first, then v2/; or None."""
    for folder in KIT_ENGINE_DIRS:
        base = tree / folder if folder else tree
        if (base / KIT_INSTALLER).is_file():
            return base
    return None


# Kit docs the install does not copy beside the engine and ask-kit does not read (2.0.0-alpha.43): bookkeeping.
# release-checklist.md and token-baseline.md from 2.0.0-alpha.46; the draft release notes from 2.0.0-alpha.49, until 2.0.0.
DOCS_SKIPPED = ("parity-ledger.md", "release-checklist.md", "token-baseline.md", "release-notes-2.0.0.md")


# The folder an export writes outside git (2.0.0-alpha.44, decision 48): the Downloads folder under your home. A
# test run sets the test-only override to an absolute folder; it is read on every call, never cached.
DOWNLOADS = "Downloads"
DOWNLOADS_OVERRIDE = "CRAV1_2_DOWNLOADS_FOR_TESTS"


def downloads_dir() -> str:
    """The Downloads folder, as an absolute path: the test override when set, else ``~/Downloads``."""
    value = os.environ.get(DOWNLOADS_OVERRIDE, "")
    if not value:
        return os.path.join(os.path.expanduser("~"), DOWNLOADS)
    if not os.path.isabs(value):
        raise ValueError(f"{DOWNLOADS_OVERRIDE}={value!r} is not an absolute folder.")
    return value


def command(skill: str) -> str:
    """The command word for one skill, ``/crav1-2-<skill>``."""
    return COMMAND_PREFIX + skill


def fill(text: str) -> str:
    """Skill, agent or rule text with every project-folder token replaced by the folder name, and every content-root
    token by the content root."""
    return text.replace(PROJECT_DIR_TOKEN, PROJECT_DIR).replace(CONTENT_ROOT_TOKEN, CONTENT_ROOT)


# Skills an earlier alpha built that fold into a final skill and word (2.0.0-alpha.27): (old skill, final skill,
# word). The words table (crav1_2.words) reads it as its built-to-final map; a word of None is the skill alone.
FOLDS = (
    ("starter", "add-to-sot", "import-repo"),
    ("import-source-changes", "add-to-sot", "import-changes"),
    ("link-to-spec", "spec", "link-notes"),
    ("scenarios", "spec", "add-scenarios"),
    ("ready-check", "walk", "ready-check"),
    ("flow-plan", "walk", "look-ahead"),
    ("show-sot", "what-do-we-know", "show-sot"),
    ("todo", "misc", None),
)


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
    # One row per skill folded into a final skill and word (2.0.0-alpha.27); its folder is gone already.
    *(("fold", COMMAND_PREFIX + old, "/" + NEW_SKILL_PREFIX + " ".join(part for part in (skill, word) if part))
      for old, skill, word in FOLDS),
)
# Codex at user level after the swap-over: the command prefix loses its 2 like the others.
NEW_CODEX_COMMAND_PREFIX = "$" + NEW_SKILL_PREFIX

# The swap-over rehearsal (2.0.0-alpha.46). In this alpha `swap-over apply` and `rollback` run only on a scratch
# copy: one whose git folder holds the marker file below (the rehearsal writes it), or a test run that sets the
# test-only override to 1. 2.0.0 lifts this. The backup folder, also in the git folder, keeps the ignored files the
# apply moved or removed, so the rollback puts them back byte for byte.
SWAP_OVER_SCRATCH = TEMP_PREFIX + "swap-over-scratch"
SWAP_OVER_BACKUP = TEMP_PREFIX + "swap-over-backup"
SWAP_OVER_OVERRIDE = "CRAV1_2_SWAP_OVER_FOR_TESTS"

# The kit-side moves of the swap-over live in scripts/swap_over_kit.py (2.0.0-alpha.48, 3.9): the shipped engine does
# not list them.
