import copy
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from test_dataset import sample

from lab.context import excerpts
from lab.dataset import build
from lab.operations import digest, execute

PATH = "src/cost.blood"


def change(line, old, new, path=PATH):
    return {
        "op": "edit",
        "path": path,
        "hunks": [{"line": line, "old": old, "new": new}],
    }


def step(action, observation=None):
    if observation is None:
        observation = {"changed": action["path"]}
    return {"action": action, "observation": observation}


def see(files, **action):
    return step(action, execute(None, action, files))


class ContextTest(unittest.TestCase):
    def setUp(self):
        self.base = {PATH: "a\nb\nc\nd\ne\nf\ng\nh\ni\nj\n"}

    def test_map_edits_back_to_original_lines_and_exclude_inserted_text(self):
        events = [
            see(self.base, op="read", path=PATH, start=2, end=2),
            step(change(2, "b\n", "new\nmore\nstill\n")),
            step(change(3, "more\n", "later\n")),
            step(change(9, "g\n", "replacement\n")),
        ]
        before = copy.deepcopy(events)
        text, index = excerpts(self.base, events)
        self.assertIn("7 g", text)
        self.assertNotIn("9 g", text)
        self.assertNotIn("replacement", text)
        self.assertNotIn("new", text)
        self.assertEqual(index["missing"], 1)
        self.assertEqual(index["replaced"], 3)
        self.assertEqual(events, before)
        self.assertTrue(self.base[PATH].startswith("a\nb\nc"))

    def test_find_only_covers_matches_actually_returned(self):
        files = {PATH: "row\n" * 50}
        events = [
            see(files, op="find", query="row"),
            step(change(2, "row\n", "two\n")),
            step(change(49, "row\n", "deep\n")),
        ]
        text, index = excerpts(files, events)
        self.assertEqual(index["missing"], 1)
        self.assertIn("49 row", text)
        self.assertNotIn("2 row", text)

    def test_new_files_and_observed_lines_do_not_need_excerpts(self):
        name = "src/other.blood"
        events = [
            see(self.base, op="read", path=PATH, start=1, end=1),
            step(change(1, "a\n", "")),
            step({"op": "create", "path": name, "text": "fn s() {}"}),
            step(change(1, "fn s() {}", "fn x() {}", name)),
        ]
        text, index = excerpts(self.base, events)
        self.assertEqual(text, "")
        self.assertFalse(index["spans"])
        self.assertEqual(index["missing"], 0)

    def test_overlapping_windows_merge_and_separate_hunks_use_original_numbering(self):
        action = change(2, "b\n", "y\nz\n")
        action["hunks"].extend(change(6, "f\n", "")["hunks"])
        text, index = excerpts(self.base, [step(action)])
        self.assertEqual(index["spans"], [{"path": PATH, "start": 1, "end": 9}])
        self.assertEqual(text.count("4 d"), 1)
        self.assertIn("6 f", text)
        self.assertNotIn("10 j", text)

    def test_cannot_inject_unrelated_text_or_private_excerpts(self):
        events = [see(self.base, op="read", path=PATH, start=1, end=2)]
        events[0]["observation"]["text"] = "1 different"
        with self.assertRaisesRegex(ValueError, "observation"):
            excerpts(self.base, events)
        with self.assertRaisesRegex(ValueError, "match"):
            excerpts(self.base, [step(change(2, "absent\n", ""))])
        with self.assertRaisesRegex(ValueError, "private"):
            excerpts({PATH: "a\n/home/someone/\n"}, [step(change(1, "a\n", "b\n"))])

    def test_remove_after_a_deletion_only_uses_the_starting_file(self):
        files = {PATH: "a\r\nb\r\nc"}
        events = [
            step(change(1, "a\r\n", "")),
            step({"op": "remove", "path": PATH, "old": "b\r\nc"}),
        ]
        text, index = excerpts(files, events)
        self.assertIn("3 c", text)
        self.assertEqual(index["missing"], 3)

    def test_opt_in_changes_only_user_context_and_adds_provenance(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            rows = [
                sample(project, str(i))
                for i, project in enumerate(("spruce", "galley", "nightjar"), 1)
            ]
            for i, row in enumerate(rows):
                new = f"value_{i}\n"
                row["events"][2] = step(change(3, "c\n", new))
                row.update(
                    version=2,
                    initial=digest(self.base),
                    final=digest({PATH: self.base[PATH].replace("c\n", new)}),
                )
            plain = root / "plain.zip"
            context = root / "context.zip"
            split = ({"blood-galley"}, {"blood-nightjar"})
            build(rows, plain, *split)
            source = [(Path(PATH), self.base[PATH].encode())]
            with patch("lab.replay.snapshot", return_value=source) as snapshot:
                build(rows, context, *split, context_from=root)
            self.assertEqual(
                [c.args[1] for c in snapshot.call_args_list], [r["base"] for r in rows]
            )
            with zipfile.ZipFile(plain) as a, zipfile.ZipFile(context) as b:
                self.assertNotIn("context", json.loads(a.read("manifest.json")))
                self.assertEqual(
                    json.loads(b.read("manifest.json"))["context"], "base-excerpts"
                )
                for name in ["train.jsonl", "validation.jsonl", "test.jsonl"]:
                    before, after = json.loads(a.read(name)), json.loads(b.read(name))
                    prompt = after["messages"][0]["content"]
                    self.assertIn("3 c", prompt)
                    self.assertNotIn("value_", prompt)
                    self.assertEqual(before["messages"][1:], after["messages"][1:])
                    self.assertEqual(before["tools"], after["tools"])

    def test_mismatched_starting_revision_rejected_before_archive_creation(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            rows = [
                sample(project, str(i))
                for i, project in enumerate(("spruce", "galley", "nightjar"), 1)
            ]
            for row in rows:
                row.update(version=1, initial="0" * 64)
            with (
                patch("lab.replay.snapshot", return_value=[]),
                self.assertRaisesRegex(ValueError, "checksum"),
            ):
                build(
                    rows,
                    root / "bad.zip",
                    {"blood-galley"},
                    {"blood-nightjar"},
                    context_from=root,
                )
            self.assertFalse((root / "bad.zip").exists())

    def test_interleaved_edits_keep_their_own_source_coordinates(self):
        cost = "src/cost.blood"
        price = "src/price.blood"
        files = {cost: "line\n" * 10, price: "line\n" * 10}
        events = [
            see(files, op="read", path=cost, start=1, end=10),
            step(change(4, "line\n", "line\nline\n", cost)),
            step(change(2, "line\n", "", price)),
            step(change(9, "line\n", "new\n", price)),
            step(change(10, "line\n", "other\n", cost)),
        ]
        text, index = excerpts(files, events)
        self.assertNotIn(cost, text)
        self.assertEqual(index["missing"], 2)
        self.assertEqual(
            index["spans"],
            [
                {"path": price, "start": 1, "end": 5},
                {"path": price, "start": 7, "end": 10},
            ],
        )

    def test_incomplete_edits_and_binary_changes_are_declined(self):
        with self.assertRaisesRegex(ValueError, "final checksum"):
            excerpts(self.base, [], "0" * 64)
        with self.assertRaisesRegex(ValueError, "Binary"):
            excerpts(
                self.base,
                [
                    step(
                        {
                            "op": "create",
                            "path": "fixtures/a.png",
                            "text": {"base64": "/w=="},
                        }
                    )
                ],
            )
