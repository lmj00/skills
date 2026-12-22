import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/shared-test-turn/scripts/turn.py"


class TestTurn(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.env = dict(os.environ, HOME=home.name, USERPROFILE=home.name)
        self.base = Path(home.name)

    def command(self, resource, code, *args):
        return [sys.executable, str(SCRIPT), resource, *args, "--", sys.executable, "-c", code]

    def invoke(self, *args):
        return subprocess.run(self.command(*args), env=self.env, cwd=self.base,
                              timeout=10, capture_output=True, text=True)

    def test_cross_directory_exclusion_and_wait(self):
        worker = self.command("test-db", "import sys; sys.stdin.readline()")
        with subprocess.Popen(worker, env=self.env, stdin=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) as first:
            try:
                self.assertEqual(first.stderr.readline().strip(), "ACQUIRED test-db")
                other = self.invoke("test-db", "open('unexpected', 'w').close()")
                self.assertEqual(other.returncode, 75)
                self.assertIn("BUSY", other.stderr)
                self.assertFalse((self.base / "unexpected").exists())
                self.assertEqual(self.invoke("second-db", "pass").returncode, 0)
                with subprocess.Popen(self.command("test-db", "pass", "--wait", "5"),
                                      env=self.env, stderr=subprocess.PIPE, text=True) as waiting:
                    first.stdin.close()
                    self.assertEqual(waiting.wait(timeout=8), 0)
            finally:
                first.stdin.close()

    def test_failure_releases_and_propagates(self):
        self.assertEqual(self.invoke("gpu", "raise SystemExit(23)").returncode, 23)
        self.assertEqual(self.invoke("gpu", "pass").returncode, 0)

    def test_reject_paths_and_negative_wait(self):
        self.assertEqual(self.invoke("../db", "pass").returncode, 2)
        self.assertEqual(self.invoke("db", "pass", "--wait", "-2").returncode, 2)


if __name__ == "__main__":
    unittest.main()
