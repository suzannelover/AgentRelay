"""Isolated tests. No client launch or real home changes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid
import unittest
from unittest.mock import patch
import yaml
import setup_relay as relay


class Installer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve() / "Demo O'Brien 工作区"
        self.config = self.home / relay.PATCH
        self.rules = self.home / relay.RULES
        self.skill = self.home / ".codex/skills/agent-pair/SKILL.md"
        self.config.parent.mkdir(parents=True)
        self.rules.parent.mkdir()
        self.log = patch("builtins.print")
        self.log.start()
        self.addCleanup(self.log.stop)

    def test_install_verify_repeat_uninstall(self):
        relay.install(self.home)
        meta = relay.verify(self.home)
        plugin = yaml.safe_load(self.config.read_bytes())[0]["insert"][0]["name"]
        self.assertEqual(Path(plugin), self.home / relay.PLUGIN / "desktop-plugin.mjs")
        self.assertTrue(Path(plugin).is_file())
        relay.install(self.home)
        self.assertEqual(relay.verify(self.home), meta)
        self.assertEqual(self.rules.read_bytes().count(b"HANDOFF_START"), 1)
        relay.uninstall(self.home)
        for p in (self.rules, self.config, self.skill, Path(plugin)):
            self.assertFalse(p.exists())
        relay.install(self.home)
        relay.verify(self.home)
        relay.uninstall(self.home)

    def test_upgrade_preserves_user_settings(self):
        self.skill.parent.mkdir(parents=True)
        self.skill.write_bytes(b"older")
        sentinel = self.skill.with_name("custom.md")
        sentinel.write_bytes(b"user")
        config = b"\xef\xbb\xbf# comment\r\n- id: original\r\n"
        self.config.write_bytes(config)
        self.rules.write_bytes(b"user rules")
        self.assertRaises(ValueError, relay.install, self.home)
        self.assertEqual(self.skill.read_bytes(), b"older")
        relay.install(self.home, upgrade=True)
        self.assertIn("# Agent Pair", self.skill.read_text(encoding="utf8"))
        with self.config.open("ab") as f:
            f.write(b"\r\n- id: later\r\n")
        with self.rules.open("ab") as f:
            f.write(b"\nmore rules")
        report = self.home / relay.PLUGIN / "reports/retain.jsonl"
        report.write_bytes(b"keep")
        relay.uninstall(self.home)
        self.assertEqual(self.skill.read_bytes(), b"older")
        self.assertEqual(sentinel.read_bytes(), b"user")
        self.assertEqual(report.read_bytes(), b"keep")
        self.assertEqual(self.config.read_bytes(), config + b"\r\n- id: later\r\n")
        self.assertEqual(self.rules.read_bytes(), b"user rules\nmore rules")

    def test_rule_opt_out_and_modified_files(self):
        relay.install(self.home, rule=False)
        self.assertFalse(self.rules.exists())
        self.skill.write_bytes(b"local changes")
        self.assertRaises(ValueError, relay.uninstall, self.home)
        self.assertEqual(self.skill.read_bytes(), b"local changes")
        self.assertTrue(self.config.exists())

    def test_empty_yaml(self):
        self.config.write_bytes(b"[]\r\n")
        relay.install(self.home)
        relay.verify(self.home)
        relay.uninstall(self.home)
        self.assertEqual(self.config.read_bytes(), b"[]\r\n")

    def test_refuse_incompatible_patch(self):
        for data in (b"other: value\n", b"- [", b"# Agent Pair Desktop BEGIN\n"):
            self.config.write_bytes(data)
            self.assertRaises(ValueError, relay.install, self.home)
            self.assertEqual(self.config.read_bytes(), data)
            self.assertFalse(self.skill.exists())

    def test_rollback_failed_write(self):
        original = relay.put
        def fail(path, data):
            if path == self.rules:
                raise OSError("simulated failure")
            original(path, data)
        with patch.object(relay, "put", side_effect=fail):
            self.assertRaises(OSError, relay.install, self.home)
        self.assertFalse(self.skill.exists())
        self.assertFalse(self.config.exists())
        self.assertFalse((self.home / relay.META).exists())

    @unittest.skipUnless(os.name == "nt", "Windows discovery and CLI")
    def test_real_installer_commands_fake_desktop(self):
        app = self.home / "fake/DeepSeek Harness.exe"
        cli = app.parent / "resources/runtime/cli/bin/dsh.cmd"
        cli.parent.mkdir(parents=True)
        # The interpreter is a PE with version metadata. Neither fake client is executed.
        app.write_bytes(Path(sys.executable).read_bytes())
        cli.write_bytes(b"@exit /b 97")
        env = dict(os.environ, USERPROFILE=str(self.home), DSH_DESKTOP_EXE=str(app),
                   DSH_HOME="", CODEX_HOME="")
        def run(*args):
            output = subprocess.run([sys.executable, "-B", "-X", "utf8", str(relay.ROOT / "setup_relay.py"), *args],
                                    capture_output=True, env=env, timeout=40)
            self.assertEqual(output.returncode, 0, output.stderr)
        run("install")
        self.assertTrue(self.skill.exists())
        # Synthetic process marker, written only inside the test home.
        ready = self.home / relay.PLUGIN / "ready.json"
        ready.write_text(json.dumps(dict(version=22, catalog=True, pid=os.getpid(),
                            boot=str(uuid.uuid4()), time=int(time.time()*1000),
                            provider="deepseek-account", model="deepseek-flash")))
        run("doctor")
        run("uninstall")
        self.assertFalse(self.skill.exists())
