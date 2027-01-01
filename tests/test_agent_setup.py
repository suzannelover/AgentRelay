"""Offline contract and process tests for a URL-driven setup. Never use real profiles."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from unittest.mock import patch

import setup_relay as relay

SPEC = json.loads((relay.ROOT / "agentrelay.json").read_text(encoding="utf8"))


class AgentSetup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=relay.ROOT)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "Test user's 临时目录"
        (self.home / ".codex").mkdir(parents=True)
        (self.home / relay.PATCH).parent.mkdir(parents=True)
        self.skill = self.home / ".codex/skills/agent-pair/SKILL.md"
        self.receipt = self.home / relay.PLUGIN / "ready.json"
        for mock in (
            patch.dict(os.environ, {"CODEX_HOME": "", "DSH_HOME": ""}),
            patch.object(relay, "windows_supported", return_value=True),
            patch.object(relay.worker, "desktop", return_value={"version": relay.TESTED_DESKTOP}),
            patch("builtins.print"),
        ):
            mock.start()
            self.addCleanup(mock.stop)

    def snapshot(self):
        return {p: p.read_bytes() if p.is_file() else None for p in self.home.rglob("*")}

    def assert_report(self, report, state):
        spec = SPEC["diagnostics"]
        self.assertEqual(report["schema_version"], spec["schema_version"])
        self.assertEqual(report["version"], SPEC["version"])
        self.assertEqual(report["state"], state, report)
        actions = spec["states"][state]
        self.assertIn(report["next_action"], actions if isinstance(actions, list) else [actions])
        self.assertEqual(report["ok"], state in spec["success_states"])
        self.assertEqual(report["live_access"], "not_tested")
        self.assertEqual(report["pairing"], "not_checked")
        self.assertNotIn(self.home.name, json.dumps(report, ensure_ascii=False))
        self.assertNotIn("private-sentinel", json.dumps(report))
        for item in report["checks"]:
            self.assertIn(item["status"], spec["check_status"])

    def inspect(self, state, command="preflight", rule=True):
        before = self.snapshot()
        report = relay.diagnostics(self.home, command, rule)
        self.assertEqual(self.snapshot(), before)
        self.assert_report(report, state)
        return report

    def test_manifest_matches_distribution(self):
        self.assertEqual(SPEC["version"], relay.VERSION)
        compat = SPEC["compatibility"]
        self.assertIn(relay.TESTED_DESKTOP, compat["dsh"]["tested"])
        pins = (relay.ROOT / "requirements.txt").read_text().splitlines()
        self.assertEqual(dict(row.split("==") for row in pins), compat["python"]["dependencies"])
        for key in (SPEC["guide"], SPEC["skill"]["path"]):
            self.assertTrue((relay.ROOT / key).is_file())
        for name in ("README.md", "README.en.md", "llms.txt"):
            text = (relay.ROOT / name).read_text(encoding="utf8")
            self.assertIn("agentrelay.json", text)
            self.assertIn(SPEC["guide"], text)
        self.assertEqual(set(SPEC["install"]["writes"]), {
            "~/.codex/skills/agent-pair", "~/.dsh/skills/agent-pair",
            "~/" + relay.PLUGIN, "~/" + relay.PATCH, "~/" + relay.STATE,
        })

    def test_fresh_and_installed(self):
        self.assertTrue(self.inspect("ready_to_install")["planned_resume_rule"])
        self.assertFalse(self.inspect("ready_to_install", rule=False)["planned_resume_rule"])
        self.inspect("not_installed", "doctor")
        relay.install(self.home, rule=False)
        self.assertEqual(self.inspect("installed")["resume_rule"], "skipped")
        self.inspect("plugin_not_ready", "doctor")
        with patch.object(relay, "plugin_running"):
            self.inspect("local_ready", "doctor")

    def test_pre_rename_rule_is_still_valid(self):
        rule = relay.blocks(self.home)[relay.RULES]
        legacy = rule.replace("## codex-DSH-bridge ·", "## AgentRelay ·", 1)
        self.assertNotEqual(legacy, rule)
        with patch.object(relay, "blocks", return_value={**relay.blocks(self.home), relay.RULES: legacy}):
            relay.install(self.home)
        before = self.snapshot()
        relay.verify(self.home)
        relay.install(self.home)
        self.assertEqual(self.snapshot(), before)
        edited = legacy.replace("Agent Pair 续办", "Edited")
        with self.assertRaises(ValueError):
            relay.append_block(relay.RULES, edited.encode(), rule)
        relay.uninstall(self.home)
        self.assertFalse((self.home / relay.RULES).exists())

    def test_existing_231_upgrade_and_rule_preference(self):
        with patch.object(relay, "VERSION", "2.3.1"):
            relay.install(self.home, rule=False)
        self.assertFalse(self.inspect("ready_to_upgrade")["planned_resume_rule"])
        self.inspect("not_installed", "doctor")
        relay.install(self.home, upgrade=True)
        self.assertEqual(self.inspect("installed")["resume_rule"], "skipped")
        relay.uninstall(self.home)
        self.assertFalse(self.skill.exists())

    def test_never_downgrade(self):
        with patch.object(relay, "VERSION", "9.0.0"):
            relay.install(self.home)
        self.inspect("conflict")
        self.assertRaises(ValueError, relay.install, self.home, True)

    def test_file_conflicts(self):
        relay.put(self.skill, b"private-sentinel")
        self.inspect("conflict")
        relay.install(self.home, upgrade=True)
        self.skill.write_bytes(b"local edits")
        self.inspect("conflict", "doctor")
        self.inspect("conflict")

    def test_invalid_yaml(self):
        (self.home / relay.PATCH).write_bytes(b"key: private-sentinel")
        self.inspect("conflict")

    def test_missing_imports(self):
        with patch.object(relay.importlib.util, "find_spec", return_value=object()) as find, \
             patch.object(relay.importlib, "import_module", side_effect=ImportError("private-sentinel")):
            self.inspect("needs_dependencies")
            find.return_value = None
            self.assertEqual(self.inspect("blocked")["next_action"], "check_python")

    def test_version_warnings(self):
        (self.home / ".codex/AGENTS.override.md").write_bytes(b"private-sentinel")
        relay.worker.desktop.return_value = {"version": "0.4.0"}
        report = self.inspect("ready_to_install")
        self.assertTrue(report["review_required"])
        self.assertEqual({x["id"] for x in report["checks"] if x["status"] == "warn"}
                         & {"desktop", "rule_precedence"}, {"desktop", "rule_precedence"})

    def test_no_profile_or_desktop(self):
        (self.home / relay.PATCH).parent.rmdir()
        relay.worker.desktop.side_effect = OSError("private-sentinel")
        self.assertEqual(self.inspect("blocked")["next_action"], "check_clients")

    def test_incompatible_platform_or_home(self):
        with patch.object(relay, "windows_supported", return_value=False):
            self.assertEqual(self.inspect("blocked")["next_action"], "check_platform")
        with patch.object(sys, "maxsize", 2**31 - 1):
            self.inspect("blocked")
        with patch.dict(os.environ, {"CODEX_HOME": str(self.root / "private-sentinel")}):
            self.assertEqual(self.inspect("blocked")["next_action"], "check_homes")
        relay.worker.desktop.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows PE metadata and process checks")
    def test_commands_from_manifest(self):
        # Use a PE with version metadata and a dummy CLI. Neither is ever executed.
        app = self.home / "mock/DeepSeek Harness.exe"
        cli = app.parent / "resources/runtime/cli/bin/dsh.cmd"
        cli.parent.mkdir(parents=True)
        cli.write_bytes(b"@exit /b 80")
        app.write_bytes(Path(sys.executable).read_bytes())
        env = dict(os.environ, USERPROFILE=str(self.home), DSH_DESKTOP_EXE=str(app))

        def invoke(name, state=None, *args):
            cmd = SPEC["commands"][name]
            result = subprocess.run([sys.executable, *cmd[1:], *args], cwd=relay.ROOT,
                                    capture_output=True, env=env, timeout=45)
            if state:
                self.assertEqual(result.stderr, b"")
                self.assertEqual(len(result.stdout.splitlines()), 1)
                data = json.loads(result.stdout)
                self.assert_report(data, state)
                self.assertEqual(result.returncode, 0 if data["ok"] else 1)
            else:
                self.assertEqual(result.returncode, 0, result.stderr)

        invoke("preflight", "ready_to_install")
        invalid = subprocess.run([sys.executable, *SPEC["commands"]["preflight"][1:], "--install-deps"],
                                 cwd=relay.ROOT, capture_output=True, env=env, timeout=10)
        self.assertEqual(invalid.returncode, 2)
        self.assertFalse(self.skill.exists())
        invoke("install")
        invoke("preflight", "installed")
        invoke("doctor", "plugin_not_ready")
        marker = dict(version=22, catalog=True, pid=os.getpid(), boot=str(uuid.uuid4()),
                      time=1, provider="deepseek-account", model="deepseek-flash")
        self.receipt.write_text(json.dumps(marker))
        invoke("doctor", "plugin_not_ready")
        marker["time"] = int(time.time()*1000)
        self.receipt.write_text(json.dumps(marker))
        invoke("doctor", "local_ready")
        invoke("uninstall")
        self.assertFalse(self.skill.exists())
        env["DSH_DESKTOP_EXE"] = str(self.home / "private-sentinel.exe")
        invoke("preflight", "blocked")

    def test_pair_status_from_manifest(self):
        shared = self.root / "shared"
        shared.mkdir()
        dsh = self.root / "work"
        dsh.mkdir()
        record = dict(version=2, initiator="codex", state="confirmed", pair_id="demo",
                      peer_entry="fixture", workspaces={"codex": str(self.home), "dsh": str(dsh)})
        (shared / "pair.json").write_text(json.dumps(record))
        cmd = SPEC["commands"]["pair_status"]
        result = subprocess.run([sys.executable, *cmd[1:-1], str(shared)], cwd=relay.ROOT,
                                capture_output=True, check=True, timeout=10)
        self.assertEqual(json.loads(result.stdout)["state"], "confirmed")
