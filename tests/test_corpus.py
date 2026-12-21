import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lab.corpus import chat, fetch, pack, validate
from lab.replay import records


def example():
    return {
        "project": "blood-spruce",
        "base": "a" * 40,
        "head": "b" * 40,
        "task": "Apply two discounts to the same ticket.",
        "summary": "Both discounts reduce the final price.",
        "events": [
            {"action": {"op": "list"}, "observation": {"files": ["src/fare.blood"]}},
            {
                "action": {"op": "test", "args": []},
                "observation": {"status": 1, "stderr": "wrong price"},
            },
            {
                "action": {
                    "op": "edit",
                    "path": "src/fare.blood",
                    "hunks": [{"line": 1, "old": "a", "new": "b"}],
                },
                "observation": {"changed": "src/fare.blood"},
            },
            {"action": {"op": "check"}, "observation": {"status": 0}},
            {
                "action": {"op": "test"},
                "observation": {"status": 0, "tests": ["two discounts"]},
            },
        ],
    }


class CorpusTest(unittest.TestCase):
    def test_chat_keeps_the_failure_and_leaves_future_results_out_of_the_prompt(self):
        row = example()
        messages = chat(row)["messages"]
        self.assertEqual(messages[0], {"role": "user", "content": row["task"]})
        self.assertNotIn(row["head"], json.dumps(messages))
        self.assertEqual(messages[-1], {"role": "assistant", "content": row["summary"]})
        for i, event in enumerate(row["events"]):
            call = messages[2 * i + 1]["tool_calls"][0]
            self.assertEqual(call["function"]["name"], event["action"]["op"])
            self.assertEqual(
                json.loads(call["function"]["arguments"]),
                {k: v for k, v in event["action"].items() if k != "op"},
            )
            result = messages[2 * i + 2]
            self.assertEqual(result["tool_call_id"], call["id"])
            self.assertEqual(json.loads(result["content"]), event["observation"])

    def test_incomplete_or_duplicate_tasks_do_not_count(self):
        row = example()
        seen = set()
        validate(row, seen)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate(row, seen)
        row["head"] = "c" * 40
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate(row, seen)
        row["events"].pop()
        with self.assertRaisesRegex(ValueError, "final"):
            validate(row, set())

    def test_nested_machine_paths_are_rejected(self):
        row = example()
        row["events"][1]["observation"]["stderr"] = "reading /home/somebody/config"
        with self.assertRaisesRegex(ValueError, "private"):
            validate(row, set())

    def test_packing_is_byte_reproducible_and_requires_successful_replay(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            first = folder / "one.jsonl.gz"
            second = folder / "two.jsonl.gz"
            with (
                patch("lab.corpus.verify", return_value=1) as verify,
                patch("lab.corpus.published"),
            ):
                pack([example()], folder, first)
                pack([example()], folder, second)
                self.assertEqual(verify.call_count, 2)
                self.assertEqual(first.read_bytes(), second.read_bytes())
                self.assertEqual(list(records(first)), [example()])
                self.assertTrue(gzip.decompress(first.read_bytes()).endswith(b"\n"))
                with self.assertRaises(FileExistsError):
                    pack([example()], folder, first)
            failed = folder / "failed.jsonl.gz"
            with (
                patch("lab.corpus.verify", side_effect=ValueError("replay")),
                patch("lab.corpus.published"),
                self.assertRaisesRegex(ValueError, "replay"),
            ):
                pack([example()], folder, failed)
            self.assertFalse(failed.exists())

    def test_fetch_clones_once_per_project_and_preserves_existing_trees(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            row = example()
            with patch("lab.corpus.subprocess.run") as run:
                fetch({row["project"]}, folder)
                run.assert_called_once_with(
                    [
                        "git",
                        "clone",
                        "https://github.com/OneNoted/blood-spruce.git",
                        folder / "blood-spruce",
                    ],
                    check=True,
                )
            tree = folder / "blood-spruce"
            tree.mkdir()
            (tree / "keep.txt").write_text("mine")
            with self.assertRaises(FileExistsError):
                fetch({row["project"]}, folder)
            self.assertEqual((tree / "keep.txt").read_text(), "mine")
            with self.assertRaises(ValueError):
                fetch({"blood-../../bad"}, folder)
