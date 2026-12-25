"""Kit 1.231.0: the 1.x update command stays on 1.x once kit 2.0 is on main and is the newest release.

- A release checkout is read from its root when the root holds the 1.x layout, else from v1/ when that does.
  The 2.0 files at the root of a tree that keeps 1.x in v1/ are never read as 1.x. Neither place: one refusal.
- Only v1.Y.Z tags are offered, fetched or named in the update notice, also when v2.0.0 and later 2.x tags are newer.
- The first-jump download names a 1.x release, not releases/latest, which is 2.0 after the cutover.
- The release asset workflow attaches the 1.x script from the root or from v1/, and never to a 2.x tag.
- The swap-over rehearsal's exact-text patches still apply once to the changed script, and it puts the two 1.x
  rule files into v1/ too, so a release made from v1/ still ships them.

Synthetic fixtures only.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ".cursor/skills/crav1/crav1-update-kit/scripts/update_kit.py"
COPIES = [
    ".claude/skills/crav1-update-kit",
    ".cursor/skills/crav1/crav1-update-kit",
    "plugins/crav1/skills/crav1-update-kit",
    "vendors/codex/.agents/skills/crav1-update-kit",
    "vendors/copilot/.github/skills/crav1-update-kit",
]
G = ["git", "-c", "user.name=tester", "-c", "user.email=tester@example.com", "-c", "init.defaultBranch=main",
     "-c", "commit.gpgsign=false"]
V1_TAG = "v1.231.0"
ASSET = "https://github.com/Crav1on/crav1-spec-kit/releases/download/v1.231.0/crav1-update-kit.py"


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


kit = load(SCRIPT, "update_kit_1231")


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run_kit(args: list[str], env: dict | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), *args], capture_output=True, text=True,
                          env={**os.environ, **(env or {})}, stdin=subprocess.DEVNULL)


def v1_files(version: str, help_text: str) -> dict[str, str]:
    """A small 1.x release: the Cursor and Claude drop-ins, the plugin file and one template."""
    return {
        "plugins/crav1/.cursor-plugin/plugin.json": json.dumps({"name": "crav1", "version": version}) + "\n",
        ".cursor/skills/crav1/crav1-docs/reference/workflow.md": f"# Workflow\n\nKit version: {version}\n",
        ".cursor/skills/crav1/crav1-help/SKILL.md": help_text,
        ".cursor/rules/crav1.mdc": "1.x rule\n",
        ".claude/skills/crav1-docs/reference/workflow.md": f"# Workflow\n\nKit version: {version}\n",
        ".claude/skills/crav1-help/SKILL.md": help_text,
        ".claude/CLAUDE.md": "1.x claude\n",
        "docs/specs/_template/spec.md": f"# Spec template {version}\n",
    }


# What the root of a kit tree holds after the 2.0.0 swap-over: the 2.0 engine, skills, plugin and docs. Every text
# carries "kit 2.0 file" so a test can tell that none of it reached the project.
V2_ROOT = {
    "crav1_2/__init__.py": "# kit 2.0 file\n",
    "install.py": "# kit 2.0 file\n",
    "cursor-plugin/plugin.json": json.dumps({"name": "crav1", "version": "2.0.0", "note": "kit 2.0 file"}) + "\n",
    "skills/crav1-help/SKILL.md": "kit 2.0 file\n",
    "docs/specs/_template/spec.md": "kit 2.0 file\n",
    ".cursor/rules/crav1.mdc": "kit 2.0 file\n",
    ".claude/CLAUDE.md": "kit 2.0 file\n",
    "CHANGELOG.md": "# Changelog\n\n## 2.0.0 (2027-01-10)\n\nkit 2.0 file\n",
}


def make_tree(folder: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        write(folder / rel, text)
    return folder


def root_release(folder: Path, version: str, help_text: str) -> Path:
    return make_tree(folder, v1_files(version, help_text))


def v1_release(folder: Path, version: str, help_text: str) -> Path:
    """A post-cutover tree: 2.0 at the root, the 1.x release in v1/."""
    make_tree(folder, V2_ROOT)
    make_tree(folder / "v1", v1_files(version, help_text))
    return folder


def project(base: Path) -> Path:
    proj = base / "proj"
    files = v1_files("1.230.1", "help 1.230.1\n")
    del files["plugins/crav1/.cursor-plugin/plugin.json"]  # a consumer project has no plugin file
    make_tree(proj, files)
    write(proj / "docs/specs/orders-api/spec.md", "# Orders API\n")
    subprocess.run([*G, "init", "-q", str(proj)], check=True)
    subprocess.run([*G, "-C", str(proj), "add", "-A"], check=True)
    subprocess.run([*G, "-C", str(proj), "commit", "-qm", "start"], check=True)
    return proj


class ReleaseRoot(unittest.TestCase):
    def test_root_layout_is_read_from_the_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = root_release(Path(tmp) / "rel", "1.231.0", "help\n")
            self.assertTrue(kit.holds_v1_layout(tree))
            self.assertEqual(kit.release_root(tree), tree)
            self.assertEqual(kit.release_layout(tree), "root")
            self.assertEqual(kit._tree_version(kit.release_root(tree)), "1.231.0")

    def test_pre_cutover_tree_with_v2_folder_is_still_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = root_release(Path(tmp) / "rel", "1.231.0", "help\n")
            write(tree / "v2/install.py", "# kit 2.0 before the swap-over\n")
            write(tree / "v2/crav1_2/__init__.py", "\n")
            self.assertEqual(kit.release_root(tree), tree)

    def test_v1_layout_is_read_from_v1(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = v1_release(Path(tmp) / "rel", "1.231.1", "help\n")
            self.assertFalse(kit.holds_v1_layout(tree))
            self.assertEqual(kit.release_root(tree), tree / "v1")
            self.assertEqual(kit.release_layout(tree), "v1")
            self.assertEqual(kit._tree_version(kit.release_root(tree)), "1.231.1")
            # v1/ itself is a release root too.
            self.assertEqual(kit.release_root(tree / "v1"), tree / "v1")

    def test_root_with_a_2x_plugin_file_is_not_1x(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = make_tree(Path(tmp) / "rel", v1_files("2.0.0", "help\n"))
            self.assertFalse(kit.holds_v1_layout(tree))
            with self.assertRaises(kit.Refuse):
                kit.release_root(tree)

    def test_neither_layout_is_one_plain_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = make_tree(Path(tmp) / "rel", V2_ROOT)
            with self.assertRaises(kit.Refuse) as caught:
                kit.release_root(tree)
            self.assertIn("holds no 1.x kit release, at its root or in v1/", caught.exception.message)
            self.assertNotIn("\n", caught.exception.message)

    def test_collect_reads_only_v1_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = v1_release(Path(tmp) / "rel", "1.231.1", "help v1\n")
            base = kit.release_root(tree)
            files = kit.collect_kit(base, {"cursor", "claude"}, release=True)
            templates = kit.collect_templates(base)
            for data in list(files.values()) + list(templates.values()):
                self.assertNotIn(b"kit 2.0 file", data)
            self.assertEqual(files[".cursor/rules/crav1.mdc"], b"1.x rule\n")
            self.assertEqual(templates["docs/specs/_template/spec.md"], b"# Spec template 1.231.1\n")


class PlanAndApply(unittest.TestCase):
    def plan(self, base: Path, old: Path, new: Path, to: str) -> subprocess.CompletedProcess[str]:
        proj = base / "proj"
        return run_kit(["plan", "--root", str(proj), "--home", str(base / "home"), "--old", str(old),
                        "--new", str(new), "--to", to, "--list-paths"])

    def test_root_layout_plan_reads_as_before(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "home").mkdir()
            project(base)
            old = root_release(base / "old", "1.230.1", "help 1.230.1\n")
            new = root_release(base / "new", "1.231.0", "help 1.231.0\n")
            done = self.plan(base, old, new, "v1.231.0")
            self.assertEqual(done.returncode, 0, done.stderr)
            body = json.loads(done.stdout)
            self.assertNotIn("release_layout", body)
            self.assertEqual(body["installed"], "1.230.1")
            self.assertIn(".cursor/skills/crav1/crav1-help/SKILL.md", body["files"]["update"])
            self.assertIn("docs/specs/_template/spec.md", body["templates"]["update"])

    def test_v1_layout_plan_and_apply_write_only_v1_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "home").mkdir()
            proj = project(base)
            old = root_release(base / "old", "1.230.1", "help 1.230.1\n")
            new = v1_release(base / "new", "1.231.1", "help 1.231.1\n")
            done = self.plan(base, old, new, "v1.231.1")
            self.assertEqual(done.returncode, 0, done.stderr)
            body = json.loads(done.stdout)
            self.assertEqual(body["release_layout"], "v1")
            listed = json.dumps(body)
            for rel in ("crav1_2/", "install.py", "cursor-plugin/", "skills/crav1-help", "CHANGELOG.md"):
                self.assertNotIn(f'"{rel}', listed)
            # The 1.x rule files are the same in both releases, so they stay: no delete, no 2.0 text.
            self.assertEqual(body["files"]["delete"], [])
            applied = run_kit(["apply", "--root", str(proj), "--home", str(base / "home"), "--old", str(old),
                               "--new", str(new), "--yes", "--list-paths"])
            self.assertEqual(applied.returncode, 0, applied.stderr)
            for path in proj.rglob("*"):
                if path.is_file() and ".git" not in path.parts:
                    self.assertNotIn(b"kit 2.0 file", path.read_bytes(), path)
            self.assertEqual((proj / ".cursor/skills/crav1/crav1-help/SKILL.md").read_text(), "help 1.231.1\n")
            self.assertEqual((proj / "docs/specs/_template/spec.md").read_text(), "# Spec template 1.231.1\n")
            self.assertFalse((proj / "skills").exists())
            self.assertFalse((proj / "crav1_2").exists())

    def test_neither_layout_plan_is_refused_in_one_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "home").mkdir()
            project(base)
            old = root_release(base / "old", "1.230.1", "help 1.230.1\n")
            new = make_tree(base / "new", V2_ROOT)
            done = self.plan(base, old, new, "v1.231.1")
            self.assertEqual(done.returncode, 2)
            self.assertEqual(done.stdout, "")
            self.assertEqual(done.stderr.strip().count("\n"), 0, done.stderr)
            self.assertIn("holds no 1.x kit release", done.stderr)

    def test_add_vendor_reads_the_v1_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = v1_release(Path(tmp) / "rel", "1.231.1", "help\n")
            self.assertEqual(kit._resolve_tree(str(tree)), (tree / "v1").resolve())


class Fetch(unittest.TestCase):
    def test_fetched_root_and_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            flat = root_release(Path(tmp) / "flat", "1.231.0", "help\n")
            nested = v1_release(Path(tmp) / "nested", "1.231.1", "help\n")
            self.assertEqual(kit.fetched_root("v1.231.0", flat), flat)
            self.assertEqual(kit.fetched_root("v1.231.1", nested), nested / "v1")

    def test_fetched_tag_with_neither_layout_is_refused_and_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = make_tree(Path(tmp) / "ck", V2_ROOT)
            with self.assertRaises(kit.Refuse) as caught:
                kit.fetched_root("v1.231.1", dest)
            self.assertIn("v1.231.1 holds no 1.x kit release", caught.exception.message)
            self.assertFalse(dest.exists())

    def test_fetch_refuses_a_2x_tag_before_any_clone(self):
        with mock.patch.object(kit, "_clone_release") as clone:
            for tag in ("v2.0.0", "v2.1.0", "2.0.0"):
                with self.assertRaises(kit.Refuse) as caught:
                    kit.fetch_release(tag, None, "https://example.invalid/kit.git")
                self.assertIn("is not a 1.x release", caught.exception.message)
            clone.assert_not_called()


LS_REMOTE = "\n".join(f"{n:040x}\trefs/tags/{tag}" for n, tag in enumerate([
    "v1.229.0", "v1.230.0", "v1.230.1", "v1.231.0", "v1.231.1",
    "v2.0.0-alpha.48", "v2.0.0-alpha.49", "v2.0.0", "v2.0.1", "v2.1.0", "v3.0.0",
])) + "\n"


class TagChoice(unittest.TestCase):
    def test_target_stays_on_the_newest_1x_tag(self):
        tags = kit.published_tags(LS_REMOTE)
        self.assertEqual(tags[-1], "v1.231.1")
        self.assertTrue(all(tag.startswith("v1.") for tag in tags))
        target = kit.resolve_target(None, tags)
        self.assertEqual(target, {"tag": "v1.231.1", "latest": True, "version": "1.231.1"})

    def test_a_2x_request_is_refused(self):
        tags = kit.published_tags(LS_REMOTE)
        for request in ("v2.0.0", "2.0.0", "to v2.1.0"):
            with self.assertRaises(kit.Refuse) as caught:
                kit.resolve_target(kit.normalize_request(request), tags)
            self.assertIn("is not a 1.x release", caught.exception.message)

    def test_resolve_target_cli_with_2x_newest(self):
        with tempfile.TemporaryDirectory() as tmp:
            listing = Path(tmp) / "tags.txt"
            listing.write_text(LS_REMOTE, encoding="utf-8")
            done = run_kit(["resolve-target", "--root", tmp, "--releases-file", str(listing)])
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(json.loads(done.stdout)["tag"], "v1.231.1")

    def test_update_notice_names_only_1x(self):
        with mock.patch.dict(os.environ, {"CRAV1_KIT_LATEST": "2.0.0"}):
            self.assertIsNone(kit._latest_release())
        with tempfile.TemporaryDirectory() as tmp:
            done = subprocess.CompletedProcess([], 0, LS_REMOTE, "")
            env = {key: value for key, value in os.environ.items() if key != "CRAV1_KIT_LATEST"}
            env["TMPDIR"] = tmp
            with mock.patch.dict(os.environ, env, clear=True), \
                    mock.patch.object(kit.tempfile, "gettempdir", return_value=tmp), \
                    mock.patch.object(kit.subprocess, "run", return_value=done):
                self.assertEqual(kit._latest_release(), "1.231.1")


class Copies(unittest.TestCase):
    def test_five_update_kit_scripts_are_identical(self):
        first = (ROOT / COPIES[0] / "scripts/update_kit.py").read_bytes()
        self.assertIn(b"def release_root(", first)
        for base in COPIES[1:]:
            self.assertEqual((ROOT / base / "scripts/update_kit.py").read_bytes(), first, base)

    def test_every_copy_documents_both_layouts(self):
        # The vendor copies carry their own front matter and command prefix, so they are checked by sentence.
        for base in COPIES:
            skill = (ROOT / base / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("the script reads the root first, then `v1/`, and never reads 2.0 files as 1.x", skill, base)
            heads_up = (ROOT / base / "references/heads-up.md").read_text(encoding="utf-8")
            self.assertIn("holds no 1.x kit release, at its root or in v1/.", heads_up, base)
            self.assertTrue(ASSET in heads_up and "releases/latest/download" not in heads_up, base)


class Download(unittest.TestCase):
    def test_no_doc_downloads_from_releases_latest(self):
        listed = subprocess.run(["git", "grep", "-l", "releases/latest/download", "--", ".", ":!scripts/tests"],
                                cwd=ROOT, capture_output=True, text=True).stdout.split()
        self.assertEqual(listed, [])

    def test_first_jump_names_a_1x_release_on_bash_and_powershell(self):
        for rel in ("docs/install.md", "docs/from-update-kit.md",
                    ".cursor/skills/crav1/crav1-update-kit/references/heads-up.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            for line in (f"curl -fsSL -o crav1-update-kit.py {ASSET}",
                         f"Invoke-WebRequest -Uri {ASSET} -OutFile crav1-update-kit.py",
                         "newest release of any line"):
                self.assertTrue(line in text, f"{rel}: {line}")


class AssetWorkflow(unittest.TestCase):
    def test_root_then_v1_and_never_a_2x_tag(self):
        text = (ROOT / ".github/workflows/kit-update-asset.yml").read_text(encoding="utf-8")
        root_path = ".cursor/skills/crav1/crav1-update-kit/scripts/update_kit.py"
        self.assertIn(f'"{root_path}"', text)
        self.assertIn(f'"v1/{root_path}"', text)
        self.assertLess(text.index(f'"{root_path}"'), text.index(f'"v1/{root_path}"'))
        self.assertIn("v1.*", text)
        self.assertIn("already attached", text)


class SwapOver(unittest.TestCase):
    def setUp(self):
        self.swap = load(ROOT / "scripts/swap_over_kit.py", "swap_over_kit_1231")

    def test_kit2_patches_still_apply_once(self):
        for base in COPIES:
            for rel, pairs in self.swap.CODE_PATCHES.items():
                text = (ROOT / base / rel).read_text(encoding="utf-8")
                for old, _new in pairs:
                    self.assertEqual(text.count(old), 1, f"{base}/{rel}: {old.splitlines()[0]!r}")

    def test_rule_files_are_copied_into_v1(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp)
            for rel in self.swap.V1_RULE_FILES:
                write(copy / rel, f"rule {rel}\n")
            subprocess.run([*G, "init", "-q", str(copy)], check=True)
            done = self.swap.v1_rule_files(copy)
            for rel in self.swap.V1_RULE_FILES:
                self.assertEqual((copy / "v1" / rel).read_text(), f"rule {rel}\n")
                self.assertTrue((copy / rel).is_file(), rel)
            self.assertEqual([row["moved"] for row in done], [1] * len(self.swap.V1_RULE_FILES))


if __name__ == "__main__":
    unittest.main()
