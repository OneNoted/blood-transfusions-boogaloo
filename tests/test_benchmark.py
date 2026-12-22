import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from lab import benchmark as bench

PACKAGE = b'Package { name: "transfer", version: "0.1.0", src: "src", entry: "transfer.main" }\n'
IMPL = "src/clock.blood"
TEST = "src/clock_tests.blood"
ORIGINAL = b"""namespace transfer

fn departure(ready: u64) -> u64 { ready }
pub fn main() -> u8 { 0u8 }
"""
BEFORE = {
    "package.blood": PACKAGE,
    IMPL: ORIGINAL,
    TEST: b'namespace transfer\ntest "on time" { assert departure(60) == 60 }\n',
    "fixtures/line": b"\x00\xff",
}
AFTER = {
    **BEFORE,
    IMPL: ORIGINAL.replace(b"{ ready }", b"{ ready + (10 - ready % 10) % 10 }"),
    TEST: BEFORE[TEST] + b'test "late" { assert departure(61) == 70 }\n',
}
PROMPT = {
    "id": "test-item",
    "base": "b" * 40,
    "project": "blood-transfer",
    "split": "test",
    "task": "Return the next train time at a ten-minute headway.",
}


class BenchmarkTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.bundle = self.root / "cases.zip"
        self.solution = self.root / "candidate"

    def prepare(self):
        case = bench.qualify(PROMPT, BEFORE, AFTER, ["on time", "late"])
        self.assertEqual(case["added"], ["late"])
        bench.write_bundle([case], self.bundle)
        return case

    def test_workspace_has_no_answers_and_a_different_correct_solution_passes(self):
        case = self.prepare()
        self.assertEqual(case["baseline"], "test")
        prompt = bench.start(self.bundle, PROMPT["id"], self.solution)
        self.assertEqual(prompt, PROMPT)
        files = {
            f.relative_to(self.solution).as_posix(): f.read_bytes()
            for f in self.solution.rglob("*")
            if f.is_file()
        }
        self.assertEqual(files, BEFORE)
        self.assertFalse(
            bench.grade(self.bundle, PROMPT["id"], self.solution)["passed"]
        )
        (self.solution / IMPL).write_bytes(
            ORIGINAL.replace(b"{ ready }", b"{ ((ready + 9) / 10) * 10 }")
        )
        result = bench.grade(self.bundle, PROMPT["id"], self.solution)
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["tests"], 2)
        self.assertEqual((self.solution / TEST).read_bytes(), BEFORE[TEST])

    def test_grading_restores_recorded_tests_and_original_manifest(self):
        self.prepare()
        (self.solution / "src").mkdir(parents=True)
        (self.solution / IMPL).write_bytes(ORIGINAL)
        (self.solution / TEST).write_bytes(b"")
        (self.solution / "package.blood").write_bytes(b"")
        result = bench.grade(self.bundle, PROMPT["id"], self.solution)
        self.assertFalse(result["passed"])
        self.assertEqual(result["stage"], "test")
        self.assertIn("late", result["stderr"] + result["stdout"])

    def test_exclude_tasks_that_pass_unchanged_or_replace_old_tests(self):
        improved = {**BEFORE, IMPL: AFTER[IMPL] + b"\n"}
        self.assertIsNone(bench.qualify(PROMPT, improved, AFTER, ["on time", "late"]))
        changed = {**AFTER, TEST: AFTER[TEST].replace(b"on time", b"before")}
        self.assertIsNone(bench.qualify(PROMPT, BEFORE, changed, ["before", "late"]))

    def test_exclude_non_source_dependencies_and_unverified_fixes(self):
        with patch.object(bench.blood, "run") as run:
            altered = {**AFTER, "examples/rows.csv": b"name\nhello\n"}
            self.assertIsNone(
                bench.qualify(PROMPT, BEFORE, altered, ["on time", "late"])
            )
            run.assert_not_called()
        with self.assertRaisesRegex(ValueError, "reference"):
            bench.qualify(PROMPT, BEFORE, {**AFTER, IMPL: b"bad"}, ["on time", "late"])

    def test_package_is_reproducible_has_no_reference_source_and_rejects_reuse(self):
        case = self.prepare()
        other = self.root / "more.zip"
        bench.write_bundle([case], other)
        self.assertEqual(other.read_bytes(), self.bundle.read_bytes())
        with zipfile.ZipFile(other) as z:
            self.assertEqual(json.loads(z.read("tasks.jsonl")), PROMPT)
            for path in z.namelist():
                self.assertNotIn(AFTER[IMPL], z.read(path))
        with self.assertRaises(FileExistsError):
            bench.write_bundle([case], self.bundle)
        with self.assertRaises(ValueError):
            bench.write_bundle([], self.root / "empty.zip")
        self.solution.mkdir()
        with self.assertRaises(FileExistsError):
            bench.start(self.bundle, PROMPT["id"], self.solution)

    def test_materialization_will_not_escape_the_working_directory(self):
        self.solution.mkdir()
        for path in (
            "../outside",
            "/absolute",
            "src/../../outside",
            "src/../other",
            "src\\trick",
        ):
            with self.subTest(path=path), self.assertRaises(ValueError):
                bench.write_files(self.solution, {path: b"bad"})
        self.assertFalse((self.root / "outside").exists())

    def test_select_only_failing_baselines_and_count_duplicate_names(self):
        missing = {
            **AFTER,
            TEST: BEFORE[TEST] + b'test "late" { assert next(61) == 70 }\n',
        }
        missing[IMPL] += b"fn next(now: u64) -> u64 { departure(now) }\n"
        case = bench.qualify(PROMPT, BEFORE, missing, ["on time", "late"])
        self.assertIn(case["baseline"], ("check", "test"))
        bench.write_bundle([case], self.bundle)
        bench.start(self.bundle, PROMPT["id"], self.solution)
        with patch.object(
            bench,
            "examine",
            return_value={"passed": True, "tests": ["on time", "on time"]},
        ):
            result = bench.grade(self.bundle, PROMPT["id"], self.solution)
        self.assertFalse(result["passed"])
        self.assertEqual(result["missing"], ["late"])

    def test_corrupted_checkpoint_is_rejected_before_start(self):
        self.prepare()
        bad = self.root / "wrong.zip"
        with (
            zipfile.ZipFile(self.bundle) as original,
            zipfile.ZipFile(bad, "w") as archive,
        ):
            for path in original.namelist():
                body = original.read(path)
                archive.writestr(path, b"changed" if body == ORIGINAL else body)
        with self.assertRaisesRegex(ValueError, "checksum"):
            bench.start(bad, PROMPT["id"], self.solution)
        self.assertFalse(self.solution.exists())

    def test_unknown_task_and_duplicate_ids_cannot_select_another_case(self):
        case = self.prepare()
        with self.assertRaisesRegex(ValueError, "distinct"):
            bench.write_bundle([case, case], self.root / "twice.zip")
        with self.assertRaisesRegex(ValueError, "No task"):
            bench.start(self.bundle, "wrong", self.solution)
        self.assertFalse(self.solution.exists())

    def test_test_driven_start_reveals_only_acceptance_tests(self):
        self.prepare()
        bench.start(self.bundle, PROMPT["id"], self.solution, with_tests=True)
        self.assertEqual((self.solution / TEST).read_bytes(), AFTER[TEST])
        self.assertEqual((self.solution / IMPL).read_bytes(), ORIGINAL)
        self.assertFalse(
            bench.grade(self.bundle, PROMPT["id"], self.solution)["passed"]
        )
        (self.solution / IMPL).write_bytes(AFTER[IMPL])
        self.assertTrue(bench.grade(self.bundle, PROMPT["id"], self.solution)["passed"])
