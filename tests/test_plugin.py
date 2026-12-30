"""Run the actual Python sender against the bundled plugin in a fake Node host."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest
from argparse import Namespace
from unittest.mock import patch
import setup_relay as relay
import desktop as d


class Plugin(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt" and shutil.which("node"), "optional Windows + Node test")
    def test_delivery(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            root = Path(tmp).resolve()
            home = root / "home"
            (root / "test-only").write_bytes(b"isolated")
            with patch("builtins.print"):
                relay.install(home)
            box = home / relay.PLUGIN
            c, w, s = (root / n for n in ("codex", "worker", "shared"))
            for path in (c, w, s):
                path.mkdir()
            (s / "pair.json").write_text(json.dumps(dict(
                version=2, initiator="codex", pair_id="demo", state="confirmed", peer_entry="fixture",
                workspaces=dict(codex=str(c), dsh=str(w)))))
            auth = c / "auth.txt"
            auth.write_bytes(b"demo demo-check offline fixture")
            key = relay.worker.digest(auth)
            prompt = c / "prompt.txt"
            prompt.write_bytes(("demo demo-check " + key + " agent-pair/tasks/demo-check.md").encode())
            args = Namespace(shared=s, pair_id="demo", task="demo-check", version="mock",
                             authorization=auth, sha256=key, action="new", approved=True,
                             prompt=prompt, create_project=False, title=None, wait=8)
            host = subprocess.Popen(["node", str(relay.ROOT / "tests/plugin-host.mjs")], cwd=root)
            cwd = Path.cwd()
            try:
                os.chdir(w)
                for _ in range(160):
                    if (box / "ready.json").is_file() or host.poll() is not None:
                        break
                    time.sleep(.05)
                with patch.object(d, "HOME", box), patch.object(d.v, "desktop", return_value={"version":"mock"}), \
                     patch.dict(os.environ, {"DSH_HOME":""}), patch("builtins.print"):
                    # Verify the actual ready marker and live PID created by the isolated host.
                    relay.plugin_running(home)
                    self.assertEqual(d.publish(args), 0)
                self.assertEqual(host.wait(timeout=12), 0)
                self.assertFalse((box / "ready.json").exists())
            finally:
                os.chdir(cwd)
                if host.poll() is None:
                    host.terminate()
                    host.wait(timeout=5)
