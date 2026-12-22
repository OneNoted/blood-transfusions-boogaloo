import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lab import benchmark, session
from lab.corpus import chat, encode
from lab.operations import changes, contents
from lab.tool_schema import TOOLS
from tests.test_benchmark import AFTER, BEFORE, IMPL, PROMPT, TEST


def call(name, arguments, tag):
    return {
        "id": tag,
        "type": "function",
        "function": {"name": name, "arguments": encode(arguments)},
    }


def message(*calls):
    return {"role": "assistant", "tool_calls": list(calls)}


def submit():
    return {
        "role": "assistant",
        "content": "The last train leaves at the next ten-minute mark.",
    }


class SessionTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name) / "attempt"
        self.bundle = Path(temp.name) / "cases.zip"
        case = benchmark.qualify(PROMPT, BEFORE, AFTER, ["on time", "late"])
        benchmark.write_bundle([case], self.bundle)

    def start(self, **options):
        return session.Session(self.bundle, PROMPT["id"], self.directory, **options)

    def test_driver_round_trips_the_same_calls_as_the_training_data(self):
        worker = self.start()
        self.assertEqual(
            worker.initial(),
            {
                "messages": [{"role": "user", "content": PROMPT["task"]}],
                "tools": TOOLS,
            },
        )
        (action,) = changes(
            {IMPL: contents(BEFORE[IMPL])}, {IMPL: contents(AFTER[IMPL])}
        )
        task = {
            "task": PROMPT["task"],
            "events": [{"action": action, "observation": {"changed": IMPL}}],
            "summary": "Finished.",
        }
        _, assistant, tool, done = chat(task)["messages"]
        self.assertEqual(worker.respond(assistant), {"messages": [tool]})
        reply = worker.respond(done)
        self.assertTrue(reply["grade"]["passed"], reply)
        self.assertEqual(reply["calls"], 1)
        self.assertEqual((self.directory / TEST).read_bytes(), BEFORE[TEST])
        with self.assertRaisesRegex(ValueError, "finished"):
            worker.respond(assistant)

    def test_compact_reports_match_the_training_format_for_success_and_failure(self):
        worker = self.start(compact_tests=True)
        success = {
            "status": 0,
            "tests": ["A", "B"],
            "stderr": "",
            "stdout": "ok passed=2 failed=0",
        }
        failure = {"status": 1, "tests": ["A", "B"], "stderr": "", "stdout": "FAIL B"}
        error = {"error": "test timed out"}
        with patch.object(
            session, "observation", side_effect=[success, failure, error, success]
        ):
            request = message(
                call("test", {}, "pass"),
                call("test", {}, "fail"),
                call("test", {}, "timeout"),
                call("run", {}, "run"),
            )
            replies = worker.respond(request)["messages"]
        self.assertEqual(
            [json.loads(m["content"]) for m in replies],
            [
                {
                    "status": 0,
                    "passed": 2,
                    "stderr": "",
                    "stdout": "ok passed=2 failed=0",
                },
                failure,
                error,
                success,
            ],
        )

    def test_multiple_calls_in_order_with_tests_visible(self):
        worker = self.start(with_tests=True)
        request = message(
            call("test", {}, "bad"),
            call("create", {"path": "examples/clock", "text": "late"}, "new"),
            call("read", {"path": "examples/clock", "start": 1, "end": 1}, "read"),
        )
        result = worker.respond(request)["messages"]
        self.assertEqual([x["tool_call_id"] for x in result], ["bad", "new", "read"])
        self.assertNotEqual(json.loads(result[0]["content"])["status"], 0)
        self.assertEqual(json.loads(result[2]["content"]), {"text": "1 late"})
        self.assertFalse(worker.respond(submit())["grade"]["passed"])

    def test_invalid_calls_are_observations_and_allow_a_retry(self):
        worker = self.start()
        invalid = [
            ("read", {"path": IMPL, "start": True, "end": 3}),
            ("read", {"path": IMPL, "start": 0, "end": 3}),
            ("run", {"args": "clock"}),
            ("edit", {"path": IMPL, "hunks": []}),
            ("edit", {"path": IMPL, "hunks": [{"line": 1, "old": "wrong", "new": ""}]}),
            ("create", {"path": "fixtures/bytes", "text": {"base64": "$"}}),
            ("remove", {"path": "src/missing.blood", "old": ""}),
            ("list", {"op": "test"}),
            ("undeclared", {}),
        ]
        for i, (name, args) in enumerate(invalid):
            row = worker.respond(message(call(name, args, str(i))))["messages"][0]
            self.assertIn("error", json.loads(row["content"]), row)
        self.assertEqual((self.directory / IMPL).read_bytes(), BEFORE[IMPL])
        self.assertFalse((self.directory / "fixtures/bytes").exists())
        row = worker.respond(message(call("list", {}, "ok")))["messages"][0]
        self.assertEqual(json.loads(row["content"])["files"], sorted(BEFORE))

    def test_bad_envelope_does_not_apply_partial_changes(self):
        worker = self.start(max_calls=2)
        update = call("remove", {"path": IMPL, "old": BEFORE[IMPL].decode()}, "once")
        invalid = [
            message(update, update),
            message(update, {}),
            {"role": "user", "content": "skip"},
            message(),
            message(update, call("list", {}, "x"), call("test", {}, "y")),
        ]
        for request in invalid:
            with self.assertRaises(ValueError):
                worker.respond(request)
        self.assertTrue((self.directory / IMPL).exists())
        worker.respond(message(call("list", {}, "a"), call("list", {}, "b")))
        with self.assertRaisesRegex(ValueError, "limit"):
            worker.respond(message(update))
        self.assertFalse(worker.respond(submit())["grade"]["passed"])

    def test_bad_arguments_and_timed_out_execution_have_tool_ids(self):
        worker = self.start()
        broken = call("list", {}, "invalid")
        broken["function"]["arguments"] = "["
        with patch(
            "lab.operations.blood.run",
            side_effect=subprocess.TimeoutExpired("test", 20),
        ):
            replies = worker.respond(message(broken, call("test", {}, "test")))[
                "messages"
            ]
        self.assertEqual([x["tool_call_id"] for x in replies], ["invalid", "test"])
        for row in replies:
            self.assertIn("error", json.loads(row["content"]))

    def test_editing_a_binary_fixture_returns_a_tool_error(self):
        worker = self.start()
        hunk = {"line": 1, "old": "", "new": "oops"}
        op = call("edit", {"path": "fixtures/line", "hunks": [hunk]}, "bytes")
        response = worker.respond(message(op))["messages"][0]
        self.assertIn("Binary", json.loads(response["content"])["error"])
        self.assertEqual(
            (self.directory / "fixtures/line").read_bytes(), BEFORE["fixtures/line"]
        )

    def test_final_grade_timeout_counts_as_a_failed_attempt(self):
        worker = self.start()
        with patch(
            "lab.benchmark.blood.run",
            side_effect=subprocess.TimeoutExpired("check", 20),
        ):
            final = worker.respond(submit())
        self.assertTrue(worker.finished)
        self.assertFalse(final["grade"]["passed"])
        self.assertEqual(final["grade"]["stage"], "timeout")

    def test_pipe_replies_to_each_message_then_stops_before_a_second_solution(self):
        commands = [
            "{",
            encode(message(call("list", {}, "a"))),
            encode(submit()),
            encode(submit()),
        ]
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "lab.session",
                self.bundle,
                PROMPT["id"],
                self.directory,
            ],
            text=True,
            capture_output=True,
            check=True,
            input="\n".join(commands) + "\n",
        )
        start, error, listing, end = [
            json.loads(line) for line in result.stdout.splitlines()
        ]
        self.assertEqual(start["tools"], TOOLS)
        self.assertIn("error", error)
        self.assertEqual(listing["messages"][0]["tool_call_id"], "a")
        self.assertFalse(end["grade"]["passed"])
        self.assertNotIn("late", encode(start))
