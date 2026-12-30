"""Compatibility checks for the previous published install ledger."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import setup_relay as relay


class Upgrade(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.patch = self.home / relay.PATCH
        self.rule = self.home / relay.RULES
        self.ledger = self.home / relay.META
        self.plugin = self.home / relay.PLUGIN / "desktop-plugin.mjs"
        self.old = self.home / relay.PLUGIN / "desktop-v22.mjs"
        quiet = patch("builtins.print")
        quiet.start()
        self.addCleanup(quiet.stop)

    def previous(self, rule=True):
        # Version 2.3 stored the old file names, without a release field.
        files = {relay.prior_path(key): b"previous" for key in relay.sources(self.home)}
        blocks = relay.blocks(self.home)
        blocks[relay.PATCH] = blocks[relay.PATCH].replace("desktop-plugin.mjs", self.old.name)
        if not rule:
            del blocks[relay.RULES]
        files.update({k: v.encode() for k, v in blocks.items()})
        for key, data in files.items():
            relay.put(self.home / key, data)
        ledger = dict(backup="backup-old", blocks=blocks, before=dict.fromkeys(files),
                      after={k: relay.fingerprint(v) for k, v in files.items()})
        relay.put(self.ledger, json.dumps(ledger).encode())

    def test_managed_upgrade(self):
        self.previous()
        self.assertRaises(ValueError, relay.install, self.home)
        relay.install(self.home, upgrade=True)
        self.assertEqual(relay.verify(self.home)["version"], relay.VERSION)
        self.assertFalse(self.old.exists())
        self.assertTrue(self.plugin.is_file())
        self.assertEqual(self.rule.read_bytes().count(b"HANDOFF_START"), 1)
        self.assertEqual(self.patch.read_bytes().count(b"agent-pair-desktop-v22"), 1)
        relay.uninstall(self.home)
        self.assertFalse(self.patch.exists())
        self.assertFalse(self.rule.exists())

    def test_preserve_rule_opt_out(self):
        self.previous(rule=False)
        relay.install(self.home, upgrade=True)
        self.assertNotIn(relay.RULES, relay.verify(self.home)["blocks"])
        self.assertFalse(self.rule.exists())

    def test_refuse_changes_and_filename_collision(self):
        self.previous()
        self.old.write_bytes(b"custom")
        self.assertRaises(ValueError, relay.install, self.home, True)
        self.assertEqual(self.old.read_bytes(), b"custom")
        self.old.write_bytes(b"previous")
        self.plugin.write_bytes(b"unrelated")
        self.assertRaises(ValueError, relay.install, self.home, True)
        self.assertEqual(self.plugin.read_bytes(), b"unrelated")
        self.assertTrue(self.old.exists())

    def test_atomic_migration(self):
        self.previous()
        original = relay.put
        def snapshot():
            return {p: p.read_bytes() for p in self.home.rglob("*")
                    if p.is_file() and not any(part.startswith("backup-") for part in p.parts)}
        def fail(p, data):
            if p == self.ledger:
                raise OSError("simulated interrupted commit")
            original(p, data)
        before = snapshot()
        with patch.object(relay, "put", side_effect=fail):
            self.assertRaises(OSError, relay.install, self.home, True)
        self.assertEqual(snapshot(), before)

    def test_preexisting_manual_plugin(self):
        old = relay.blocks(self.home)[relay.PATCH].replace(self.plugin.name, self.old.name)
        relay.put(self.patch, old.encode())
        relay.put(self.old, b"manual")
        relay.install(self.home, upgrade=True)
        relay.verify(self.home)
        self.assertIn(self.plugin.name, self.patch.read_text(encoding="utf8"))
        relay.uninstall(self.home)
        self.assertEqual(self.patch.read_bytes(), old.encode())
        self.assertEqual(self.old.read_bytes(), b"manual")
