import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from test_corpus import example

from lab.corpus import pack
from lab.replay import ordered, records


class ParallelTest(unittest.TestCase):
    def test_handles_out_of_order_completion_with_bounded_input(self):
        second = Event()
        pulled = []

        def rows():
            for n in range(10):
                pulled.append(n)
                yield n

        def check(n):
            if n == 0:
                self.assertTrue(second.wait(2))
            if n == 1:
                second.set()
            return n * 2

        results = ordered(check, rows(), 2)
        self.assertEqual(next(results), 0)
        self.assertEqual(pulled, [0, 1])
        self.assertEqual(list(results), list(range(2, 20, 2)))

    def test_sequential_replay_is_lazy_and_job_counts_must_be_positive(self):
        rows = iter([1, 2])
        self.assertEqual(next(ordered(str, rows, 1)), "1")
        self.assertEqual(next(rows), 2)
        for jobs in (0, -1):
            with self.assertRaisesRegex(ValueError, "positive"):
                list(ordered(str, [], jobs))

    def test_replay_failure_leaves_no_partial_file(self):
        rows = [example(), dict(example(), head="c" * 40, task="Change the fare.")]
        with tempfile.TemporaryDirectory() as work, patch("lab.corpus.published"):
            directory = Path(work)
            first = directory / "first.jsonl.gz"
            second = directory / "second.jsonl.gz"
            failed = directory / "failed.jsonl.gz"
            with patch("lab.corpus.verify", return_value=2) as verify:
                pack(iter(rows), directory, first)
                pack(iter(rows), directory, second, jobs=2)
                self.assertEqual(verify.call_count, 4)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertEqual(list(records(second)), rows)

            def fail_one(row, projects):
                if row["head"] == "c" * 40:
                    raise ValueError("observation mismatch")
                return 1

            with (
                patch("lab.corpus.verify", side_effect=fail_one),
                self.assertRaisesRegex(ValueError, "observation mismatch"),
            ):
                pack(iter(rows), directory, failed, jobs=2)
            self.assertFalse(failed.exists())

    def test_duplicate_check_is_shared_across_workers(self):
        with (
            tempfile.TemporaryDirectory() as work,
            patch("lab.corpus.published"),
            patch("lab.corpus.verify"),
        ):
            directory = Path(work)
            output = directory / "duplicate.jsonl.gz"
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                pack([example(), example()], directory, output, jobs=2)
            self.assertFalse(output.exists())
