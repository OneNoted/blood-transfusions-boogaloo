import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from test_corpus import example

from lab.corpus import encode
from lab.dataset import build, training_calls
from lab.replay import records


def sample(project, marker):
    row = example()
    row["project"] = "blood-" + project
    row["task"] += " " + marker
    row["head"] = marker * 40
    row["events"][2]["action"]["hunks"][0]["new"] = marker
    return row


class DatasetTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / "example.zip"
        self.rows = [
            sample("spruce", "1"),
            sample("galley", "2"),
            sample("quarry", "3"),
            sample("spruce", "4"),
        ]

    def export(self, rows, path=None):
        return build(rows, path or self.output, {"blood-galley"}, {"blood-quarry"})

    def test_compact_reports_replace_only_successful_test_name_lists(self):
        for row in self.rows:
            row["events"][1]["observation"]["tests"] = ["compounding", "decimals"]
            row["events"][-1]["observation"]["stdout"] = "ok passed=1 failed=0"
        self.export(self.rows)
        small = self.root / "compact.zip"
        build(self.rows, small, {"blood-galley"}, {"blood-quarry"}, compact_tests=True)
        with zipfile.ZipFile(self.output) as full, zipfile.ZipFile(small) as compact:
            self.assertNotIn("test_reports", json.loads(full.read("manifest.json")))
            self.assertEqual(
                json.loads(compact.read("manifest.json"))["test_reports"],
                "compact-success",
            )
            for part in ("train", "validation", "test"):
                file = part + ".jsonl"
                for original, changed in zip(
                    full.read(file).splitlines(),
                    compact.read(file).splitlines(),
                    strict=True,
                ):
                    source, result = json.loads(original), json.loads(changed)
                    last = source["messages"][-2]
                    before = json.loads(last["content"])
                    self.assertEqual(before.pop("tests"), ["two discounts"])
                    self.assertEqual(
                        json.loads(result["messages"][-2]["content"]),
                        {**before, "passed": 1},
                    )
                    last.update(result["messages"][-2])
                    self.assertEqual(source, result)
        self.assertEqual(
            self.rows[0]["events"][-1]["observation"]["tests"], ["two discounts"]
        )

    def test_splits_are_deterministic_linked_and_never_share_projects(self):
        self.export(self.rows)
        other = self.root / "other.zip"
        self.export(reversed(self.rows), other)
        self.assertEqual(self.output.read_bytes(), other.read_bytes())
        with zipfile.ZipFile(self.output) as z:
            index = list(map(json.loads, z.read("index.jsonl").splitlines()))
            manifest = json.loads(z.read("manifest.json"))
            self.assertEqual(manifest["records"], 4)
            self.assertEqual(len(index), 4)
            self.assertEqual({r["head"] for r in index}, {r["head"] for r in self.rows})
            for name, project in [
                ("train", "blood-spruce"),
                ("validation", "blood-galley"),
                ("test", "blood-quarry"),
            ]:
                part = [r for r in index if r["split"] == name]
                self.assertEqual({r["project"] for r in part}, {project})
                data = z.read(name + ".jsonl")
                meta = manifest["splits"][name]
                self.assertEqual(meta["sha256"], hashlib.sha256(data).hexdigest())
                lines = data.splitlines()
                self.assertEqual(len(lines), meta["records"])
                for r in part:
                    line = lines[r["line"] - 1]
                    self.assertEqual(r["sha256"], hashlib.sha256(line).hexdigest())
                    message = json.loads(line)
                    self.assertNotIn(r["head"], line.decode())
                    names = {t["function"]["name"] for t in message["tools"]}
                    calls = message["messages"][1:-1:2]
                    for m in calls:
                        self.assertIn(m["tool_calls"][0]["function"]["name"], names)
        with self.assertRaises(FileExistsError):
            self.export(self.rows)

    def test_empty_overlapping_and_unknown_holdouts_leave_no_partial_output(self):
        for validation, test in [
            (set(), {"blood-quarry"}),
            ({"blood-galley"}, {"blood-galley"}),
            ({"blood-galley", "blood-spruce"}, {"blood-quarry"}),
            ({"blood-other", "blood-spruce"}, {"blood-quarry"}),
        ]:
            with self.assertRaises(ValueError):
                build(self.rows, self.output, validation, test)
            self.assertFalse(self.output.exists())

    def test_duplicate_tasks_and_patches_are_rejected_across_splits(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.export(self.rows + self.rows)
        self.rows[0]["events"][2] = self.rows[1]["events"][2]
        with self.assertRaisesRegex(ValueError, "patch"):
            self.export(self.rows)
        self.assertFalse(self.output.exists())

    def test_repeated_final_checks_only_collapse_when_success_is_identical(self):
        row = self.rows[0]
        events = row["events"]
        events[-2:-2] = [
            {
                "action": {"op": e["action"]["op"], "args": []},
                "observation": e["observation"].copy(),
            }
            for e in events[-2:]
        ]
        original = encode(row)
        self.assertEqual(training_calls(events), events[:3] + events[-2:])
        self.assertEqual(encode(row), original)
        events[-3]["observation"]["status"] = 1
        self.assertEqual(training_calls(events), events)
        events[-3]["observation"]["status"] = 0
        events[-3]["observation"]["tests"] = ["different"]
        self.assertEqual(training_calls(events), events)

    def test_public_recordings_have_full_coverage(self):
        batch = Path(__file__).resolve().parents[1] / "data/batch-0001.jsonl.gz"
        rows = list(records(batch))
        self.export(rows)
        with zipfile.ZipFile(self.output) as z:
            index = list(map(json.loads, z.read("index.jsonl").splitlines()))
            self.assertEqual(len(index), 256)
            for record in index:
                self.assertGreaterEqual(record["calls"], 4)
