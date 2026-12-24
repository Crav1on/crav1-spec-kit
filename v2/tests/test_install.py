"""install, uninstall, and status against a temp home. The project's content root is left alone."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest

from support import SOT, V2, VIEWS, temp_dir
from crav1_2 import names as kit_names  # noqa: E402
from crav1_2 import names

INSTALL = V2 / "install.py"


def run(home, *words):
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(INSTALL), "--home", str(home), *words],
        text=True,
        capture_output=True,
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class Install(unittest.TestCase):
    def setUp(self):
        self.home = temp_dir()
        self.addCleanup(lambda: __import__("shutil").rmtree(self.home, ignore_errors=True))

    def test_no_1x_installs_and_round_trips(self):
        dry = run(self.home, "install", "dry-run")
        self.assertEqual(dry.returncode, 0, dry.stderr)
        self.assertFalse((self.home / names.USER_DIR).exists())
        body = json.loads(dry.stdout)
        self.assertFalse(body["one_x"]["found"])
        self.assertIn("No installed 1.x", body["one_x"]["note"])
        # 2.0.0-alpha.43 (C145): Codex is a vendor added at user level with add-vendor codex, not a skip note.
        self.assertEqual(body["vendors"], ["claude", "cursor"])
        self.assertIn("add-vendor codex", body["codex"])
        installed = run(self.home, "install")
        self.assertEqual(installed.returncode, 0, installed.stderr)
        plugin = self.home / ".cursor" / "plugins" / "local" / kit_names.PLUGIN_ID / ".cursor-plugin" / "plugin.json"
        manifest = json.loads(plugin.read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], kit_names.PLUGIN_ID)
        self.assertEqual(manifest["version"], "2.0.0-alpha.49")
        skill = self.home / ".claude" / "skills" / f"{kit_names.SKILL_PREFIX}help" / "SKILL.md"
        self.assertIn("alpha", skill.read_text(encoding="utf-8").lower())
        self.assertFalse((self.home / ".claude" / "CLAUDE.md").exists())
        self.assertFalse((self.home / ".agents").exists())
        self.assertFalse((self.home / names.CODEX_SKILLS).exists())
        # The kit docs the help words read sit beside the engine; the parity ledger does not.
        engine_home = self.home / names.ENGINE_HOME
        self.assertTrue((engine_home / "README.md").is_file())
        self.assertTrue((engine_home / "CHANGELOG.md").is_file())
        self.assertFalse((engine_home / "docs" / "parity-ledger.md").exists())
        # Nor the release bookkeeping (2.0.0-alpha.46).
        self.assertFalse((engine_home / "docs" / "release-checklist.md").exists())
        self.assertFalse((engine_home / "docs" / "token-baseline.md").exists())
        agent =self.home / ".claude" / "agents" / f"{kit_names.SKILL_PREFIX}source-extractor-agent.md"
        cursor_agent = self.home / ".cursor" / "plugins" / "local" / kit_names.PLUGIN_ID / "agents" / agent.name
        self.assertEqual(agent.read_bytes(), cursor_agent.read_bytes())
        gap = self.home / ".claude" / "agents" / f"{kit_names.SKILL_PREFIX}gap-finder-agent.md"
        cursor_gap = self.home / ".cursor" / "plugins" / "local" / kit_names.PLUGIN_ID / "agents" / gap.name
        self.assertEqual(gap.read_bytes(), cursor_gap.read_bytes())
        self.assertIn(f"{kit_names.SKILL_PREFIX}gap-finder-agent", gap.read_text(encoding="utf-8"))
        installed_skills = sorted(path.name for path in (self.home / ".claude" / "skills").iterdir()
                                  if path.name.startswith(names.SKILL_PREFIX))
        # The 2.0.0-alpha.33 roster: 13 folders, review new (commit came in alpha.28).
        self.assertEqual(installed_skills, [names.SKILL_PREFIX + name for name in (
            "add-to-sot", "build", "commit", "design", "help", "misc", "review", "review-pr", "ship", "spec",
            "verify", "walk", "what-do-we-know")])
        # Six agents (2.0.0-alpha.33 adds the three review agents), the same bytes in both hosts.
        installed_agents = sorted(path.name for path in (self.home / ".claude" / "agents").iterdir()
                                  if path.name.startswith(names.SKILL_PREFIX))
        self.assertEqual(installed_agents, [names.SKILL_PREFIX + name + "-agent.md" for name in (
            "architecture-critic", "build-task", "gap-finder", "plan-review", "security-review", "source-extractor")])
        for name in installed_agents:
            cursor_copy = self.home / ".cursor" / "plugins" / "local" / kit_names.PLUGIN_ID / "agents" / name
            self.assertEqual((self.home / ".claude" / "agents" / name).read_bytes(), cursor_copy.read_bytes())
        for name in installed_skills:
            claude_skill = self.home / ".claude" / "skills" / name / "SKILL.md"
            cursor_skill = self.home / ".cursor" / "plugins" / "local" / kit_names.PLUGIN_ID / "skills" / name / "SKILL.md"
            self.assertEqual(claude_skill.read_bytes(), cursor_skill.read_bytes())
            # Installed text names the real folder where the kit text carries the token (2.0.0-alpha.21).
            source = (V2 / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            installed = claude_skill.read_text(encoding="utf-8")
            self.assertNotIn(names.PROJECT_DIR_TOKEN, installed)
            self.assertEqual(installed, source.replace(names.PROJECT_DIR_TOKEN, names.PROJECT_DIR))
        engine = self.home / names.USER_DIR / "engine"
        probe = subprocess.run(
            [sys.executable, "-c", "import crav1_2; print(crav1_2.ENGINE)"],
            text=True,
            capture_output=True,
            env={**__import__("os").environ, "PYTHONPATH": str(engine)},
        )
        self.assertEqual(probe.stdout.strip(), "2.0.0-alpha.49", probe.stderr)
        report = json.loads(run(self.home, "status").stdout)
        self.assertTrue(report["installed"])
        self.assertEqual(report["changed"], [])
        self.assertEqual(report["vendors"], ["claude", "cursor"])
        skill.write_text(skill.read_text(encoding="utf-8") + "\nlocal edit\n", encoding="utf-8")
        removed = run(self.home, "uninstall")
        self.assertEqual(removed.returncode, 0, removed.stderr)
        kept = json.loads(removed.stdout)["kept"]
        self.assertTrue(any(item["path"].endswith("SKILL.md") and item["reason"] == "hash differs" for item in kept))
        self.assertTrue(skill.is_file())
        self.assertFalse(plugin.exists())
        self.assertIn("local edit", skill.read_text(encoding="utf-8"))

    def test_old_1x_is_refused_and_a_current_1x_is_allowed(self):
        plugin = self.home / ".cursor" / "plugins" / "local" / "crav1" / ".cursor-plugin" / "plugin.json"
        write(plugin, json.dumps({"name": "crav1", "version": "1.204.0"}) + "\n")
        refused = run(self.home, "install")
        self.assertEqual(refused.returncode, 2)
        self.assertIn("1.205.0", refused.stderr)
        self.assertFalse((self.home / names.USER_DIR).exists())
        self.assertFalse((self.home / ".claude" / "skills" / f"{kit_names.SKILL_PREFIX}help").exists())
        plugin.write_text(json.dumps({"name": "crav1", "version": "1.205.0"}) + "\n", encoding="utf-8")
        workflow = self.home / ".claude" / "skills" / "crav1-docs" / "reference" / "workflow.md"
        write(workflow, "Kit version: 1.204.0\n")
        still = run(self.home, "install")
        self.assertEqual(still.returncode, 2, still.stderr)
        self.assertIn("1.204.0", still.stderr)
        workflow.write_text("Kit version: 1.205.0\n", encoding="utf-8")
        ok = run(self.home, "install")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        status = json.loads(run(self.home, "status").stdout)
        self.assertTrue(status["one_x"]["found"])
        self.assertTrue(status["one_x"]["ok"])

    def test_uninstall_leaves_project_state_and_protected_paths(self):
        project = temp_dir()
        self.addCleanup(lambda: __import__("shutil").rmtree(project, ignore_errors=True))
        index = f"{SOT}/index.md"
        ready = f"{VIEWS}/ready.md"
        write(project / index, "project index\n")
        write(project / names.PROJECT_DIR / "events.jsonl", "project events\n")
        before = {
            index: (project / index).read_bytes(),
            f"{names.PROJECT_DIR}/events.jsonl": (project / names.PROJECT_DIR / "events.jsonl").read_bytes(),
        }
        self.assertEqual(run(self.home, "install").returncode, 0)
        write(self.home / index, "home sot\n")
        write(self.home / ready, "home view\n")
        write(self.home / names.PROJECT_DIR / "events.jsonl", "home events\n")
        record = self.home / names.USER_DIR / "installed.json"
        data = json.loads(record.read_text(encoding="utf-8"))
        data["files"][index] = __import__("hashlib").sha256(b"home sot\n").hexdigest()
        data["files"][ready] = __import__("hashlib").sha256(b"home view\n").hexdigest()
        data["files"][f"{names.PROJECT_DIR}/events.jsonl"] = __import__("hashlib").sha256(b"home events\n").hexdigest()
        record.write_text(json.dumps(data), encoding="utf-8")
        removed = run(self.home, "uninstall")
        self.assertEqual(removed.returncode, 0, removed.stderr)
        kept = json.loads(removed.stdout)["kept"]
        # Everything under the content root is protected, the SoT and the views alike.
        for rel in (index, ready):
            self.assertTrue(any(item["path"] == rel and item["reason"] == "protected" for item in kept), rel)
        self.assertEqual((self.home / index).read_text(encoding="utf-8"), "home sot\n")
        self.assertEqual((self.home / ready).read_text(encoding="utf-8"), "home view\n")
        self.assertEqual((self.home / names.PROJECT_DIR / "events.jsonl").read_text(encoding="utf-8"), "home events\n")
        self.assertEqual((project / index).read_bytes(), before[index])
        self.assertEqual((project / names.PROJECT_DIR / "events.jsonl").read_bytes(),
                         before[f"{names.PROJECT_DIR}/events.jsonl"])

    def test_install_removes_retired_skill_folders(self):
        self.assertEqual(run(self.home, "install").returncode, 0)
        record_path = self.home / names.INSTALL_RECORD
        record = json.loads(record_path.read_text(encoding="utf-8"))
        sha = __import__("hashlib").sha256
        claude = f"{names.CLAUDE_SKILLS}/{names.SKILL_PREFIX}todo"
        cursor = f"{names.CURSOR_PLUGIN}/skills/{names.SKILL_PREFIX}flow-plan"
        old = {f"{claude}/SKILL.md": b"old todo\n", f"{cursor}/SKILL.md": b"old flow\n",
               f"{cursor}/references/plan.md": b"old plan\n", f"{claude}/references/edited.md": b"as installed\n",
               f"{names.CLAUDE_SKILLS}/someone-else/SKILL.md": b"not the kit's\n"}
        for rel, data in old.items():
            (self.home / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.home / rel).write_bytes(data)
            record["files"][rel] = sha(data).hexdigest()
        record_path.write_text(json.dumps(record), encoding="utf-8")
        (self.home / claude / "references" / "edited.md").write_bytes(b"changed by hand\n")
        stray = self.home / claude / "notes.md"
        stray.write_text("not in the record\n", encoding="utf-8")
        dry = json.loads(run(self.home, "install", "dry-run").stdout)
        self.assertEqual(dry["retired"], sorted(rel for rel in old if "someone-else" not in rel))
        self.assertTrue((self.home / cursor / "SKILL.md").is_file())  # a dry run removes nothing
        done = json.loads(run(self.home, "install").stdout)
        self.assertEqual(done["retired_kept"], [{"path": f"{claude}/references/edited.md", "reason": "hash differs"}])
        self.assertFalse((self.home / cursor).exists())
        self.assertFalse((self.home / claude / "SKILL.md").exists())
        self.assertTrue(stray.is_file())
        self.assertTrue((self.home / claude / "references" / "edited.md").is_file())
        self.assertTrue((self.home / names.CLAUDE_SKILLS / "someone-else" / "SKILL.md").is_file())
        self.assertTrue((self.home / names.CLAUDE_SKILLS / f"{names.SKILL_PREFIX}walk" / "SKILL.md").is_file())
        after = json.loads(record_path.read_text(encoding="utf-8"))
        self.assertFalse(any(f"{names.SKILL_PREFIX}todo" in rel or f"{names.SKILL_PREFIX}flow-plan" in rel
                             for rel in after["files"]))

    def test_the_flow_file_and_the_walk_skill_are_listed_and_removed_safely(self):
        dry = json.loads(run(self.home, "install", "dry-run").stdout)
        flow = f"{names.USER_DIR}/engine/crav1_2/flows/tighten-and-plan.yaml"
        skill_files = ["SKILL.md", "references/look-ahead.md", "references/plan.md", "references/show.md",
                       "references/check.md", "references/parts.md"]
        self.assertIn(flow, dry["files"])
        for rel in skill_files:
            self.assertIn(f".claude/skills{kit_names.COMMAND_PREFIX}walk/{rel}", dry["files"])
            self.assertIn(f"{kit_names.CURSOR_PLUGIN}/skills{kit_names.COMMAND_PREFIX}walk/{rel}", dry["files"])
        self.assertFalse(any("__pycache__" in rel for rel in dry["files"]))
        self.assertEqual(run(self.home, "install").returncode, 0)
        installed = self.home / flow
        self.assertEqual(installed.read_bytes(), (V2 / "crav1_2" / "flows" / "tighten-and-plan.yaml").read_bytes())
        engine = self.home / names.USER_DIR / "engine"
        checked = subprocess.run(
            [sys.executable, "-X", "utf8", "-m", "crav1_2", "flow", "check", "tighten-and-plan"],
            text=True, capture_output=True, cwd=self.home,
            env={**__import__("os").environ, "PYTHONPATH": str(engine)},
        )
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertIn("no problems", checked.stdout)
        installed.write_text(installed.read_text(encoding="utf-8") + "# local edit\n", encoding="utf-8")
        stray = self.home / ".claude" / "skills" / f"{kit_names.SKILL_PREFIX}walk" / "notes.md"
        stray.write_text("not listed\n", encoding="utf-8")
        removed = json.loads(run(self.home, "uninstall").stdout)
        self.assertIn({"path": flow, "reason": "hash differs"}, removed["kept"])
        self.assertIn(f".claude/skills{kit_names.COMMAND_PREFIX}walk/SKILL.md", removed["deleted"])
        self.assertTrue(installed.is_file())
        self.assertTrue(stray.is_file())
        self.assertFalse((self.home / ".claude" / "skills" / f"{kit_names.SKILL_PREFIX}walk" / "SKILL.md").exists())
        self.assertFalse((self.home / ".claude" / "skills" / f"{kit_names.SKILL_PREFIX}walk" / "references").exists())

    def test_dry_run_uninstall_deletes_nothing(self):
        self.assertEqual(run(self.home, "install").returncode, 0)
        before = sorted(p.relative_to(self.home).as_posix() for p in self.home.rglob("*") if p.is_file())
        dry = run(self.home, "uninstall", "dry-run")
        self.assertEqual(dry.returncode, 0, dry.stderr)
        self.assertTrue(json.loads(dry.stdout)["dry_run"])
        after = sorted(p.relative_to(self.home).as_posix() for p in self.home.rglob("*") if p.is_file())
        self.assertEqual(before, after)


class InstallRecord(unittest.TestCase):
    def test_install_record_strips_origin_credentials(self):
        # 2.0.0-alpha.47 (rollup 3.17): the origin URL keeps no user or token in the install record.
        import shutil  # noqa: PLC0415

        import install  # noqa: PLC0415

        root, home = temp_dir(), temp_dir()
        self.addCleanup(lambda: shutil.rmtree(root, ignore_errors=True))
        self.addCleanup(lambda: shutil.rmtree(home, ignore_errors=True))
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        subprocess.run(["git", "-C", str(root), "remote", "add", "origin",
                        "https://user:token@example.com/sample-org/sample-repo.git"], check=True)
        source = install.kit_source(root)
        self.assertEqual(source, "https://example.com/sample-org/sample-repo.git")
        install._write_record(home, {}, source=source)
        record = (home / names.INSTALL_RECORD).read_text(encoding="utf-8")
        self.assertNotIn("token", record)
        self.assertNotIn("user:", record)
        self.assertEqual(json.loads(record)["source"], "https://example.com/sample-org/sample-repo.git")
        for url, kept in (("https://user@example.com/sample-org/sample-repo.git",
                           "https://example.com/sample-org/sample-repo.git"),
                          ("ssh://git@example.com/sample-org/sample-repo.git",
                           "ssh://git@example.com/sample-org/sample-repo.git"),
                          ("ssh://git:token@example.com/sample-org/sample-repo.git",
                           "ssh://git@example.com/sample-org/sample-repo.git"),
                          ("https://example.com/sample-org/sample-repo.git",
                           "https://example.com/sample-org/sample-repo.git"),
                          ("git@example.com:sample-org/sample-repo.git", "git@example.com:sample-org/sample-repo.git"),
                          ("/tmp/sample-repo", "/tmp/sample-repo")):
            with self.subTest(url=url):
                self.assertEqual(install.without_credentials(url), kept)


class SkillText(unittest.TestCase):
    """Skill and agent text names the project folder only through the token (2.0.0-alpha.21)."""

    def test_no_literal_project_folder_in_skill_or_agent_text(self):
        # 2.0.0-alpha.49: the text may name the 1.x record files (the Markdown todos, kit.json, flags.local.json,
        # chain.json): from the swap-over they sit under the same folder name, but a 1.x file is not the 2.0 project
        # folder written without its token. Told apart by what the text names, the 1.x record files.
        from crav1_2.paths import ONE_X_TODOS  # noqa: PLC0415

        literal = re.compile(re.escape("." + kit_names.PLUGIN_ID) + r"(?![\w-])")
        one_x_files = (*ONE_X_TODOS, kit_names.LEGACY_1X_KIT, kit_names.LEGACY_1X_FLAGS, kit_names.LEGACY_1X_CHAIN)

        def without_one_x(text: str) -> str:
            for name in one_x_files:
                text = re.sub(re.escape(name) + r"(?![\w.-])", "", text)
            return text

        # The check still catches a real literal 2.0 project folder, beside a 1.x file or alone.
        real = f"`.{kit_names.PLUGIN_ID}/events.jsonl` and `{ONE_X_TODOS[0]}`"
        self.assertIsNotNone(literal.search(without_one_x(real)))
        files = [*(V2 / "skills").rglob("*.md"), *(V2 / "agents").glob("*.md"), V2 / "cursor-plugin" / "plugin.json"]
        self.assertTrue(files)
        for path in files:
            with self.subTest(path=path.relative_to(V2).as_posix()):
                self.assertIsNone(literal.search(without_one_x(path.read_text(encoding="utf-8"))))

    def test_every_token_is_filled_at_install(self):
        sys.path.insert(0, str(V2))
        import install  # noqa: PLC0415

        payload = dict(install.payloads(V2))
        tokened = [path for path in (V2 / "skills").rglob("*.md") if names.PROJECT_DIR_TOKEN in path.read_text("utf-8")]
        self.assertTrue(tokened)
        for rel, data in payload.items():
            if rel.endswith(".md") and "/engine/" not in rel:
                self.assertNotIn(names.PROJECT_DIR_TOKEN.encode("utf-8"), data, rel)


if __name__ == "__main__":
    unittest.main()
