import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import chdir, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from lab import blood
from lab.operations import changes, execute, sources
from lab.replay import verify
from tools.record import record


class InputTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.projects = Path(work.name).resolve()
        self.root = self.projects / "blood-inputs"
        shutil.copytree(blood.ROOT / "tests/departures", self.root)
        (self.root / "examples").mkdir()
        (self.root / "fixtures").mkdir()

    def test_text_and_binary_fixture_changes_round_trip(self):
        sample = self.root / "examples" / "scan.q"
        binary = self.root / "fixtures" / "image.png"
        sample.write_bytes(b"one\r\ntwo")
        binary.write_bytes(b"\x89PNG")
        before = sources(self.root, 2)
        self.assertIn("fixtures/image.png", before)
        self.assertNotIn("fixtures/image.png", sources(self.root, 1))
        sample.write_bytes(b"one\r\nthree\r\n")
        binary.write_bytes(b"\xff\xfe")
        after = sources(self.root, 2)
        for action in changes(after, before):
            execute(self.root, action, after)
        self.assertEqual(sample.read_bytes(), b"one\r\ntwo")
        self.assertEqual(binary.read_bytes(), b"\x89PNG")
        self.assertEqual(
            execute(self.root, {"op": "find", "query": "two"}, after)["matches"],
            ["examples/scan.q:2 two"],
        )

    def test_recording_preserves_the_input_seen_at_each_step(self):
        def git(*args):
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=t@example.org",
                    "-c",
                    "commit.gpgsign=false",
                    *args,
                ],
                cwd=self.root,
                check=True,
            )

        git("init", "-q")
        git("add", ".")
        git("commit", "-qm", "Base timetable")
        sample = self.root / "examples" / "times.csv"
        with (
            chdir(self.root),
            patch("tools.record.ROOT", self.projects),
            redirect_stdout(StringIO()),
        ):
            record(self.root, "start", "Read departure times and add a timetable test")
            sample.write_text("6,12,18\n")
            record(self.root, "read", "examples/times.csv", "1", "1")
            sample.write_text("6,12,19\n")
            record(self.root, "read", "examples/times.csv", "1", "1")
            with (self.root / "src/clock.blood").open("a") as sink:
                sink.write('\ntest "new timetable" { assert departure(17, 6) == 18 }\n')
            git("add", ".")
            git("commit", "-qm", "New timetable")
            record(self.root, "finish", "Checked depart at minute 18.")
        row = json.loads(
            next((self.projects / "runs/live/blood-inputs").glob("*.json")).read_text()
        )
        self.assertEqual(row["version"], 2)
        self.assertEqual(
            [
                e["observation"]["text"]
                for e in row["events"]
                if e["action"]["op"] == "read"
            ],
            ["1 6,12,18", "1 6,12,19"],
        )
        self.assertEqual(verify(row, self.projects), 3)
        row["events"] = [
            e
            for e in row["events"]
            if e["action"]["op"] != "edit"
            or e["action"]["path"] != "examples/times.csv"
        ]
        with self.assertRaisesRegex(ValueError, "observation"):
            verify(row, self.projects)
