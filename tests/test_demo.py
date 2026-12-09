"""The demo must run offline, exit 0, and tell the before/after story."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

DEMO = Path(__file__).resolve().parent.parent / "demo" / "run_demo.py"


class TestDemo(unittest.TestCase):
    def test_demo_runs_and_shows_before_and_after(self):
        proc = subprocess.run([sys.executable, "-B", str(DEMO)], capture_output=True, text=True,
                              encoding="utf-8", timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Agent readiness: NOT_READY", proc.stdout)
        self.assertIn("Agent readiness: READY", proc.stdout)
        self.assertIn("visitors per variant", proc.stdout)
        self.assertIn("over_pacing", proc.stdout)
        self.assertIn("Optimised", proc.stdout)


if __name__ == "__main__":
    unittest.main()
