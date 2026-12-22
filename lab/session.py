import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import benchmark, operations
from .corpus import encode, tool_content
from .tool_schema import TOOLS

DEFAULT_LIMIT = 128
PARAMETERS = {
    tool["function"]["name"]: tool["function"]["parameters"] for tool in TOOLS
}


def matches(value, spec):
    if "oneOf" in spec:
        return sum(matches(value, choice) for choice in spec["oneOf"]) == 1
    match spec["type"]:
        case "string":
            return isinstance(value, str)
        case "integer":
            return type(value) is int and value >= spec["minimum"]
        case "array":
            return (
                isinstance(value, list)
                and len(value) >= spec.get("minItems", 0)
                and all(matches(x, spec["items"]) for x in value)
            )
        case "object":
            fields = spec["properties"]
            return (
                isinstance(value, dict)
                and set(spec["required"]) <= value.keys() <= fields.keys()
                and all(matches(item, fields[key]) for key, item in value.items())
            )
        case _:
            raise ValueError("Unsupported tool parameter type")


def observation(directory, function):
    name = function.get("name")
    if not isinstance(name, str) or name not in PARAMETERS:
        return {"error": "Unknown function"}
    args = function.get("arguments")
    if not isinstance(args, str):
        return {"error": "Expected JSON-encoded function arguments"}
    try:
        values = json.loads(args)
        if not matches(values, PARAMETERS[name]):
            return {"error": f"Arguments do not match the {name} schema"}
        files = operations.sources(directory, version=2)
        return operations.execute(directory, {"op": name, **values}, files)
    except subprocess.TimeoutExpired:
        return {"error": f"{name} timed out"}
    except (ValueError, OSError, KeyError, RecursionError) as error:
        return {"error": str(error).replace(str(directory) + "/", "")}


class Session:
    def __init__(
        self,
        bundle,
        task,
        directory,
        *,
        with_tests=False,
        max_calls=DEFAULT_LIMIT,
        compact_tests=False,
    ):
        if max_calls < 1:
            raise ValueError("Choose a positive tool call limit")
        self.bundle = bundle
        self.task = task
        self.directory = directory.resolve()
        prompt = benchmark.start(bundle, task, self.directory, with_tests=with_tests)
        self.prompt = prompt["task"]
        self.max_calls = max_calls
        self.compact_tests = compact_tests
        self.calls = 0
        self.finished = False

    def initial(self):
        return {"messages": [{"role": "user", "content": self.prompt}], "tools": TOOLS}

    def respond(self, message):
        if self.finished:
            raise ValueError("This attempt is finished")
        if not isinstance(message, dict) or message.get("role") != "assistant":
            raise ValueError("Expected an assistant message")
        calls = message.get("tool_calls")
        if calls is None or calls == []:
            answer = message.get("content")
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError("Provide tool calls or a final answer")
            self.finished = True
            return {
                "calls": self.calls,
                "grade": benchmark.grade(self.bundle, self.task, self.directory),
            }
        if not isinstance(calls, list):
            raise TypeError("Expected a list of tool calls")
        if self.calls + len(calls) > self.max_calls:
            raise ValueError(
                "Tool call limit reached. Submit a final answer or request fewer calls."
            )
        seen = set()
        for call in calls:
            if (
                not isinstance(call, dict)
                or call.get("type") != "function"
                or not isinstance(call.get("function"), dict)
            ):
                raise ValueError("Expected a function call")
            tag = call.get("id")
            if not isinstance(tag, str) or not tag or tag in seen:
                raise ValueError(
                    "Each tool call in a message needs a distinct string ID"
                )
            tag.encode()
            seen.add(tag)
        self.calls += len(calls)
        replies = []
        for call in calls:
            result = observation(self.directory, call["function"])
            replies.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": tool_content(
                        call["function"].get("name"), result, self.compact_tests
                    ),
                }
            )
        return {"messages": replies}


def main():
    parser = argparse.ArgumentParser(
        description="Run one trusted benchmark attempt with the training tools over JSON lines"
    )
    parser.add_argument("bundle", type=Path)
    parser.add_argument("task")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--with-tests", action="store_true")
    parser.add_argument("--max-calls", type=int, default=DEFAULT_LIMIT)
    parser.add_argument(
        "--compact-tests",
        action="store_true",
        help="Replace test names with a count when the whole suite passes",
    )
    args = parser.parse_args()
    session = Session(**vars(args))
    print(encode(session.initial()), flush=True)
    for line in sys.stdin:
        try:
            response = session.respond(json.loads(line))
        except (ValueError, TypeError, RecursionError) as error:
            if session.finished:
                raise
            response = {"error": str(error)}
        print(encode(response), flush=True)
        if session.finished:
            return
    raise SystemExit("Input ended before a final answer")


if __name__ == "__main__":
    main()
