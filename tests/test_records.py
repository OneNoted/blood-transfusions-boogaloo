import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lab import blood
from lab.operations import changes, digest, execute, sources
from lab.replay import verify
from tools.record import record


class RecordingTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.projects = Path(work.name)
        self.root = self.projects / "blood-example"
        shutil.copytree(blood.ROOT / "tests/departures", self.root)

    def test_missing_descriptions_do_not_create_or_advance_a_record(self):
        for op in ("start", "finish"):
            for args in [(), (" ",), ("undefined",), ("two", "arguments")]:
                with (
                    self.subTest(op=op, args=args),
                    self.assertRaisesRegex(ValueError, "description"),
                ):
                    record(self.root, op, *args)

    def test_skip_environment_cannot_hide_a_test(self):
        with patch.dict(os.environ, {"BLOOD_TEST_SKIP": "minute", "BLOOD_QUIET": "1"}):
            result = blood.run(self.root, "test")
        self.assertEqual(len(result["tests"]), 2)
        self.assertNotIn(str(self.root), str(result))
        with self.assertRaisesRegex(ValueError, "nonempty"):
            blood.run(self.root, "test", "-k", "typo")

    def test_source_actions_round_trip(self):
        before = sources(self.root)
        after = {
            "package.blood": before["package.blood"]
            .replace("0.1.0", "0.2.0")
            .replace("transfer.main", "city.main"),
            "src/nested/city.blood": "namespace city\n",
        }
        for action in changes(before, after):
            execute(self.root, action)
        self.assertEqual(sources(self.root), after)

    def test_mismatched_hunk_cannot_overwrite_code(self):
        before = sources(self.root)
        action = {
            "op": "edit",
            "path": "package.blood",
            "hunks": [{"line": 1, "old": "stale\n", "new": "replacement\n"}],
        }
        with self.assertRaises(ValueError):
            execute(self.root, action)
        self.assertEqual(sources(self.root), before)

    def test_edits_stay_in_the_project(self):
        for path in ["../other.blood", "src/../../other.blood", "README.md"]:
            with self.assertRaises(ValueError):
                execute(self.root, {"op": "create", "path": path, "text": "invalid"})

    def test_replay_checks_actions_and_final_commit(self):
        def git(*args):
            return subprocess.check_output(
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
                text=True,
            ).strip()

        git("init", "-q")
        git("add", ".")
        git("commit", "-qm", "Start")
        before = sources(self.root)
        row = {
            "version": 1,
            "compiler": blood.REVISION,
            "origin": "development",
            "project": self.root.name,
            "base": git("rev-parse", "HEAD"),
            "initial": digest(before),
        }
        after = before.copy()
        path = "src/clock.blood"
        after[path] += (
            '\ntest "no wait for a train at midnight" { assert departure(0, 5) == 0 }\n'
        )
        actions = [{"op": "list"}, *changes(before, after), {"op": "test"}]
        row["events"] = [
            {"action": a, "observation": execute(self.root, a)} for a in actions
        ]
        git("commit", "-qam", "Test midnight")
        row.update(head=git("rev-parse", "HEAD"), final=digest(after))
        self.assertEqual(verify(row, self.projects), 3)
        row["events"][-1]["observation"]["stdout"] = "unverified"
        with self.assertRaisesRegex(ValueError, "observation"):
            verify(row, self.projects)
        row["final"] = row["initial"]
        with self.assertRaisesRegex(ValueError, "submitted commit"):
            verify(row, self.projects)
