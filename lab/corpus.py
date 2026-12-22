import argparse
import gzip
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from . import blood
from .replay import add_jobs, ordered, records, verify

PRIVATE = re.compile(
    r"/(?:home|Users|tmp|var/tmp|run/user)/|[.]ssh/|github_pat_|ghp_[A-Za-z0-9]{30,}"
    r"|-----BEGIN [^\n]*PRIVATE KEY|(?:^|\s)Bearer [A-Za-z0-9_-]{20,}",
    re.IGNORECASE,
)


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def validate(row, seen):
    if not re.fullmatch("blood-[a-z0-9-]+", row["project"]) or not all(
        re.fullmatch("[a-f0-9]{40}", row[key]) for key in ("base", "head")
    ):
        raise ValueError("Invalid project or commit id")
    if not row["task"].strip() or not row["summary"].strip():
        raise ValueError("Missing task or result")
    if PRIVATE.search(encode(row)):
        raise ValueError("Potential private information in recording")
    end = row["events"][-2:]
    if (
        [e["action"] for e in end] != [{"op": "check"}, {"op": "test"}]
        or any(e["observation"]["status"] for e in end)
        or not end[1]["observation"]["tests"]
    ):
        raise ValueError("Missing successful final check and test")
    keys = {
        ("commit", row["project"], row["head"]),
        ("task", " ".join(row["task"].casefold().split())),
    }
    if keys & seen:
        raise ValueError("Duplicate commit or task")
    seen.update(keys)


def published(row, projects):
    git = ["git", "-C", projects / row["project"]]
    parents = subprocess.check_output(
        [*git, "show", "-s", "--format=%P", row["head"]], text=True
    ).split()
    if parents != [row["base"]]:
        raise ValueError("Expected one commit after the recorded base")
    subprocess.run(
        [*git, "merge-base", "--is-ancestor", row["head"], "origin/main"], check=True
    )


def fetch(names, projects):
    projects.mkdir(parents=True, exist_ok=True)
    for name in sorted(names):
        if not re.fullmatch("blood-[a-z0-9-]+", name):
            raise ValueError(f"Bad project name: {name}")
        repo = projects / name
        url = f"https://github.com/OneNoted/{name}.git"
        if not repo.exists():
            subprocess.run(["git", "clone", url, repo], check=True)
            continue
        if not (repo / ".git").exists():
            raise FileExistsError(repo)
        remote = subprocess.check_output(
            ["git", "-C", repo, "remote", "get-url", "origin"], text=True
        ).strip()
        if remote not in (url, f"git@github.com:OneNoted/{name}.git"):
            raise ValueError(f"Unexpected origin for {name}")
        subprocess.run(["git", "-C", repo, "fetch", "origin", "main"], check=True)


def pack(rows, projects, output, previous=(), *, jobs=1):
    if not output.name.endswith(".jsonl.gz"):
        raise ValueError("Choose a .jsonl.gz output")
    if output.exists():
        raise FileExistsError(output)
    seen = set()
    for path in previous:
        for old in records(path):
            validate(old, seen)

    def validated():
        for row in rows:
            validate(row, seen)
            yield row

    def replay_line(row):
        published(row, projects)
        verify(row, projects)
        return encode(row)

    lines = list(ordered(replay_line, validated(), jobs))
    if not lines:
        raise ValueError("No completed tasks")
    payload = ("\n".join(lines) + "\n").encode()
    with output.open("xb") as stream:
        stream.write(gzip.compress(payload, compresslevel=9, mtime=0))
    return len(lines)


def tool_content(name, result, compact_tests):
    if (
        compact_tests
        and name == "test"
        and result.get("status") == 0
        and result.get("tests")
    ):
        result = result.copy()
        result["passed"] = len(result.pop("tests"))
    return encode(result)


def chat(row, *, compact_tests=False):
    messages = [{"role": "user", "content": row["task"]}]
    for i, step in enumerate(row["events"]):
        args = step["action"].copy()
        function = {"name": args.pop("op"), "arguments": encode(args)}
        call = {"type": "function", "id": f"call_{i}", "function": function}
        messages.append({"role": "assistant", "tool_calls": [call]})
        messages.append(
            {
                "role": "tool",
                "tool_call_id": call["id"],
                "content": tool_content(
                    function["name"], step["observation"], compact_tests
                ),
            }
        )
    messages.append({"role": "assistant", "content": row["summary"]})
    return {"messages": messages}


def main():
    parser = argparse.ArgumentParser(
        description="Publish and inspect verified Blood development recordings"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    package = commands.add_parser("pack")
    download = commands.add_parser("fetch")
    for command in [package, download]:
        command.add_argument("--projects", type=Path, default=blood.ROOT / "projects")
    package.add_argument("--output", type=Path, required=True)
    add_jobs(package)
    package.add_argument("--previous", type=Path, action="append", default=[])
    for command in [
        package,
        download,
        commands.add_parser("chat"),
        commands.add_parser("stats"),
    ]:
        command.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    rows = (r for path in args.files for r in records(path))
    if args.command == "fetch":
        fetch({row["project"] for row in rows}, args.projects)
        return
    if args.command == "pack":
        count = pack(rows, args.projects, args.output, args.previous, jobs=args.jobs)
        print(f"Verified and wrote {count} recordings")
        return
    seen = set()
    counts = Counter()
    failures = 0
    for row in rows:
        validate(row, seen)
        if args.command == "chat":
            print(encode(chat(row)))
        else:
            counts[row["project"]] += 1
            failures += any(e["observation"].get("status", 0) for e in row["events"])
    if args.command == "stats":
        print(
            encode(
                {
                    "total": counts.total(),
                    "with_failed_run": failures,
                    "by_project": counts,
                }
            )
        )


if __name__ == "__main__":
    main()
