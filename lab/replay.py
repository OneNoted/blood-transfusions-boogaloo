import argparse
import gzip
import io
import json
import re
import subprocess
import tarfile
import tempfile
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import blood
from .operations import INPUTS, contents, digest, execute, sources


def snapshot(repo, commit):
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("Expected a complete Git commit ID")
    blob = subprocess.check_output(["git", "-C", repo, "archive", commit])
    with tarfile.open(fileobj=io.BytesIO(blob)) as archive:
        for member in archive:
            if member.isfile():
                path = Path(member.name)
                if path.is_absolute() or ".." in path.parts:
                    raise ValueError("Invalid archive member")
                yield path, archive.extractfile(member).read()


def tree(repo, row, field, checksum, *, recorded_only=False):
    if row["version"] not in (1, 2):
        raise ValueError("Unsupported recording version")
    files = {
        p.as_posix(): data
        for p, data in snapshot(repo, row[field])
        if p.as_posix() == "package.blood" or p.parts[0] in ("src", *INPUTS)
    }
    recorded = {
        p: contents(data)
        for p, data in files.items()
        if p == "package.blood"
        or p.startswith("src/")
        and p.endswith(".blood")
        or row["version"] == 2
        and p.split("/")[0] in INPUTS
    }
    if digest(recorded) != row[checksum]:
        revision = "submitted commit" if field == "head" else "starting commit"
        raise ValueError(
            f"Bad {field} checksum for {revision} {row['project']} {row[field]}"
        )
    return recorded if recorded_only else files


def checkout(root, repo, commit):
    for path, data in snapshot(repo, commit):
        if path.name == "package.blood" or path.parts[0] in (
            "src",
            "examples",
            "fixtures",
        ):
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_bytes(data)


def replay(row, projects, root):
    if row["compiler"] != blood.REVISION or row["version"] not in (1, 2):
        raise ValueError("Unsupported compiler or trace version")
    if not re.fullmatch(r"blood-[a-z0-9-]+", row["project"]):
        raise ValueError("Expected a Blood repository name")
    repo = projects / row["project"]
    checkout(root, repo, row["base"])
    (root / "build").mkdir()
    if row["origin"] != "development":
        raise ValueError("Unknown origin")
    submitted = tree(repo, row, "head", "final")
    if row["version"] == 1:
        for name, data in submitted.items():
            if name.split("/")[0] in INPUTS:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(data)
    files = sources(root, row["version"])
    if digest(files) != row["initial"]:
        raise ValueError("Starting tree mismatch")
    for number, event in enumerate(row["events"], 1):
        action = event["action"]
        actual = execute(root, action, files)
        if actual != event["observation"]:
            raise ValueError(
                f"Different observation at step {number} ({action['op']}): {str(actual)[:350]}"
            )
    if digest(sources(root, row["version"])) != row["final"]:
        raise ValueError("Final tree mismatch")
    if blood.run(root, "check")["status"]:
        raise ValueError("Submission failed check")
    suite = blood.run(root, "test")
    if suite["status"]:
        raise ValueError("Submission failed tests")
    return len(suite["tests"])


def verify(row, projects):
    with tempfile.TemporaryDirectory() as work:
        return replay(row, projects, Path(work))


def ordered(work, rows, jobs):
    if jobs < 1:
        raise ValueError("The number of jobs must be positive")
    if jobs == 1:
        yield from map(work, rows)
        return
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        pending = deque()
        for row in rows:
            pending.append(pool.submit(work, row))
            if len(pending) == jobs:
                yield pending.popleft().result()
        while pending:
            yield pending.popleft().result()


def add_jobs(parser):
    def positive(text):
        n = int(text)
        if n < 1:
            raise argparse.ArgumentTypeError("The number of jobs must be positive")
        return n

    parser.add_argument(
        "--jobs", type=positive, default=1, help="Concurrent replays (default 1)"
    )


def records(path):
    if path.name == "active.json":
        return
    if path.name.endswith(".jsonl.gz"):
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            yield from map(json.loads, stream)
    elif path.suffix == ".jsonl":
        with path.open(encoding="utf-8") as stream:
            yield from map(json.loads, stream)
    else:
        yield json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(
        description="Replay project actions in fresh directories"
    )
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--projects", type=Path, default=blood.ROOT / "projects")
    add_jobs(parser)
    args = parser.parse_args()

    def run(row):
        count = verify(row, args.projects)
        return f"{row['project']} {row['head'][:10]} {count} tests passed"

    rows = (row for path in args.files for row in records(path))
    total = 0
    for result in ordered(run, rows, args.jobs):
        total += 1
        print(result, flush=True)
    if total == 0:
        parser.error("No completed tasks")
    print(f"Replayed {total} tasks")


if __name__ == "__main__":
    main()
