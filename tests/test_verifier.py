import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from lab.blood import BINARY as BLOOD

ROOT = Path(__file__).resolve().parents[1]


class VerifierTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name) / "departures"
        shutil.copytree(ROOT / "tests/departures", self.root)

    def blood(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("BLOOD_")}
        return subprocess.run(
            [BLOOD, *args],
            cwd=self.root,
            env=env,
            text=True,
            capture_output=True,
            check=False,
            timeout=10,
        )

    def test_wrong_departure_is_detected_and_fixed(self):
        path = self.root / "src/clock.blood"
        fixed = path.read_text()
        path.write_text(
            fixed.replace(
                "ready + (headway - ready % headway) % headway",
                "ready / headway * headway",
            )
        )
        self.assertEqual(self.blood("check").returncode, 0)
        broken = self.blood("test")
        self.assertEqual(broken.returncode, 1)
        self.assertIn("FAIL wait for the next departure", broken.stdout)
        self.assertEqual(self.blood("run").stdout, "Next train at minute 60\n")
        path.write_text(fixed)
        self.assertEqual(self.blood("check").returncode, 0)
        tests = self.blood("test")
        self.assertEqual(tests.returncode, 0)
        self.assertIn("ok passed=2 failed=0", tests.stdout)
        run = self.blood("run")
        self.assertEqual(run.returncode, 0)
        self.assertEqual(run.stdout, "Next train at minute 70\n")
