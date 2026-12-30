"""Offline test entrypoint. Use a writable extracted directory."""
import os
import sys
from pathlib import Path
import unittest

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / "agent-pair/scripts"))
os.chdir(root)
suite = unittest.defaultTestLoader.discover(str(root / "tests"))
sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
