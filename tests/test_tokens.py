import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from test_dataset import sample
from test_sft import Template

from lab.dataset import build, sha
from lab.tokens import convert


class TokenArchiveTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.input = self.root / "source.zip"
        self.output = self.root / "tokens.zip"
        rows = [
            sample("spruce", "1"),
            sample("galley", "2"),
            sample("quarry", "3"),
            sample("spruce", "4"),
        ]
        rows[3]["task"] += "xyz" * 8000
        build(rows, self.input, {"blood-galley"}, {"blood-quarry"})

    def test_examples_are_never_cut_and_projects_remain_separate(self):
        report = convert(self.input, self.output, Template(), 8192, {"id": "test"})
        with zipfile.ZipFile(self.input) as original:
            self.assertEqual(
                report["source_manifest_sha256"], sha(original.read("manifest.json"))
            )
        self.assertEqual(report["files"]["train.jsonl"]["records"], 1)
        self.assertEqual(report["files"]["overflow/train.jsonl"]["records"], 1)
        with zipfile.ZipFile(self.output) as z:
            self.assertEqual(json.loads(z.read("manifest.json")), report)
            listings = [json.loads(line) for line in z.read("index.jsonl").splitlines()]
            self.assertEqual(len(listings), 4)
            self.assertEqual(report["index_sha256"], sha(z.read("index.jsonl")))
            for entry in listings:
                filename = entry["file"]
                payload = z.read(filename)
                record = payload.splitlines()[entry["line"] - 1]
                row = json.loads(record)
                self.assertEqual(sha(record), entry["sha256"])
                self.assertEqual(sha(payload), report["files"][filename]["sha256"])
                self.assertEqual(entry["tokens"], len(row["input_ids"]))
                self.assertEqual(
                    entry["supervised"], sum(v != -100 for v in row["labels"])
                )
                self.assertEqual(
                    entry["tokens"] > 8192, filename.startswith("overflow/")
                )
                self.assertTrue(
                    filename.endswith(
                        {
                            "blood-spruce": "train",
                            "blood-galley": "validation",
                            "blood-quarry": "test",
                        }[entry["project"]]
                        + ".jsonl"
                    )
                )
                self.assertEqual(row["labels"][-2], Template.eos_token_id)
        second = self.root / "copy.zip"
        convert(self.input, second, Template(), 8192, {"id": "test"})
        self.assertEqual(self.output.read_bytes(), second.read_bytes())
        with self.assertRaises(FileExistsError):
            convert(self.input, self.output, Template(), 8192, {"id": "test"})

    def test_tampered_conversation_or_index_stops_the_build(self):
        for changed in ("test.jsonl", "index.jsonl"):
            with (
                zipfile.ZipFile(self.input) as z,
                zipfile.ZipFile(self.root / "bad.zip", "w") as bad,
            ):
                for name in z.namelist():
                    bad.writestr(
                        name, z.read(name) + (b" " if name == changed else b"")
                    )
            with self.assertRaisesRegex(ValueError, "digest"):
                convert(self.root / "bad.zip", self.output, Template(), 8192, {})
            self.assertFalse(self.output.exists())

    def test_invalid_budget_rejected_without_writing(self):
        with self.assertRaisesRegex(ValueError, "positive"):
            convert(self.input, self.output, Template(), 0, {})
        self.assertFalse(self.output.exists())
