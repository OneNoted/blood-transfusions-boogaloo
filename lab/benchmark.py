import argparse
import io
import json
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

from . import blood
from .corpus import encode, published
from .dataset import divide, lines, sha
from .operations import INPUTS, contents, digest
from .replay import records, snapshot


def production(path):
    return (
        path.startswith("src/")
        and path.endswith(".blood")
        and not path.endswith("_tests.blood")
    )


def write_files(root, files):
    for path, data in files.items():
        name = Path(path)
        if (
            not name.parts
            or name.is_absolute()
            or ".." in name.parts
            or name.as_posix() != path
            or "\\" in path
            or not (path == "package.blood" or name.parts[0] in ("src", *INPUTS))
        ):
            raise ValueError(f"Unexpected checkpoint path {path}")
        target = root / path
        if not target.resolve().is_relative_to(root.resolve()):
            raise ValueError("File outside checkpoint")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)


def examine(files):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        write_files(root, files)
        (root / "build").mkdir()
        for stage in ("check", "test"):
            result = blood.run(root, stage)
            if result["status"]:
                return {**result, "passed": False, "stage": stage}
    return {"passed": True, "tests": result["tests"]}


def qualify(prompt, before, after, expected):
    delta = {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)}
    checks = {
        p: after[p]
        for p in delta
        if p.startswith("src/") and p.endswith("_tests.blood") and p in after
    }
    edits = {p for p in delta if production(p)}
    if not edits or not checks or delta != edits | checks.keys():
        return None
    if not any(path.endswith("_tests.blood") for path in before):
        return None
    original = examine(before)
    if not original["passed"]:
        return None
    previous = Counter(original["tests"])
    target = Counter(expected)
    if not previous < target:
        return None
    reference = examine(after)
    if not reference["passed"] or Counter(reference["tests"]) != target:
        raise ValueError(f"Failed reference suite for {prompt['id']}")
    baseline = examine({**before, **checks})
    if baseline["passed"] or baseline["status"] != 1:
        return None
    return {
        "prompt": prompt,
        "before": before,
        "checks": checks,
        "expected": sorted(expected),
        "added": sorted((target - previous).elements()),
        "baseline": baseline["stage"],
    }


def write_bundle(cases, output):
    entries = sorted(cases, key=lambda row: row["prompt"]["id"])
    prompts = [e["prompt"] for e in entries]
    ids = {p["id"] for p in prompts}
    if not ids or len(ids) != len(prompts):
        raise ValueError("Choose distinct, nonempty benchmark cases")
    blobs = {}
    index = []
    for case in entries:
        item = {key: case[key] for key in ("expected", "added", "baseline")}
        item["id"] = case["prompt"]["id"]
        for kind in ("before", "checks"):
            item[kind] = {}
            for path, data in case[kind].items():
                key = sha(data)
                item[kind][path] = key
                blobs[key] = data
        index.append(item)
    manifest = {
        "format": 1,
        "compiler": blood.REVISION,
        "tasks": len(entries),
        "splits": Counter(p["split"] for p in prompts),
        "baseline": Counter(item["baseline"] for item in index),
        "added_tests": sum(len(e["added"]) for e in index),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:

        def add(name, data):
            archive.writestr(
                zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED
            )

        add("manifest.json", lines([manifest]))
        add("tasks.jsonl", lines(prompts))
        add("grading.jsonl", lines(index))
        for key in sorted(blobs):
            add("blobs/" + key, blobs[key])
    with output.open("xb") as target:
        target.write(buffer.getbuffer())
    return manifest


def lookup(archive, name, task):
    with archive.open(name) as stream:
        for raw in stream:
            row = json.loads(raw)
            if row["id"] == task:
                return row
    raise ValueError(f"No task with id {task}")


def load(bundle, task, *, grading):
    with zipfile.ZipFile(bundle) as archive:
        meta = json.loads(archive.read("manifest.json"))
        if meta["format"] != 1 or meta["compiler"] != blood.REVISION:
            raise ValueError("Unsupported benchmark format or compiler")
        prompt = lookup(archive, "tasks.jsonl", task)
        item = lookup(archive, "grading.jsonl", task)
        paths = item["before"]
        if grading:
            paths |= item["checks"]
        files = {}
        for path, key in paths.items():
            body = archive.read("blobs/" + key)
            if sha(body) != key:
                raise ValueError(f"File checksum mismatch for {path}")
            files[path] = body
        return prompt, files, item["expected"]


def start(bundle, task, destination, *, with_tests=False):
    prompt, files, _ = load(bundle, task, grading=with_tests)
    destination.mkdir(parents=True)
    write_files(destination, files)
    (destination / "build").mkdir()
    return prompt


def grade(bundle, task, solution):
    _, files, expected = load(bundle, task, grading=True)
    active = {p: data for p, data in files.items() if not production(p)}
    if not (solution / "src").is_dir():
        raise ValueError("Expected a candidate directory with src/")
    for path in (solution / "src").rglob("*.blood"):
        relative = path.relative_to(solution).as_posix()
        if path.is_symlink() or not path.resolve().is_relative_to(solution.resolve()):
            raise ValueError("Candidate contains a linked file")
        if production(relative) and path.is_file():
            active[relative] = path.read_bytes()
    result = examine(active)
    if result["passed"] and not Counter(expected) <= Counter(result["tests"]):
        return {
            "passed": False,
            "stage": "missing tests",
            "missing": sorted(
                (Counter(expected) - Counter(result["tests"])).elements()
            ),
        }
    return {**result, "tests": len(result.get("tests", []))}


def tree(repo, row, field, checksum):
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
        raise ValueError(f"Bad {field} checksum for {row['project']} {row[field]}")
    return files


def candidates(rows, projects, validation, test):
    groups = divide(rows, validation, test)
    for split in ("validation", "test"):
        for row in groups[split]:
            if row["compiler"] != blood.REVISION or row["version"] not in (1, 2):
                raise ValueError("Unsupported recording")
            published(row, projects)
            project = row["project"]
            repo = projects / project
            prompt = {
                "id": project + "-" + row["base"][:12],
                "project": project,
                "base": row["base"],
                "task": row["task"],
                "split": split,
            }
            case = qualify(
                prompt,
                tree(repo, row, "base", "initial"),
                tree(repo, row, "head", "final"),
                row["events"][-1]["observation"]["tests"],
            )
            if case:
                yield case


def main():
    parser = argparse.ArgumentParser(
        description="Test new implementations against recorded behavior"
    )
    commands = parser.add_subparsers(dest="action", required=True)
    package = commands.add_parser("build")
    package.add_argument("--projects", type=Path, default=blood.ROOT / "projects")
    package.add_argument("--validation", action="append", required=True)
    package.add_argument("--test", action="append", required=True)
    package.add_argument("--output", type=Path, required=True)
    package.add_argument("files", nargs="+", type=Path)
    for action in ("list", "start", "grade"):
        tool = commands.add_parser(action)
        tool.add_argument("bundle", type=Path)
        if action == "start":
            tool.add_argument(
                "--with-tests",
                action="store_true",
                help="Include the new acceptance tests in the starting project",
            )
        if action != "list":
            tool.add_argument("task")
            tool.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.action == "build":
        if args.output.exists() or args.output.suffix != ".zip":
            parser.error("Choose a new .zip file")
        rows = (r for path in args.files for r in records(path))
        cases = candidates(rows, args.projects, set(args.validation), set(args.test))
        print(encode(write_bundle(cases, args.output)))
    elif args.action == "list":
        with zipfile.ZipFile(args.bundle) as archive:
            print(archive.read("tasks.jsonl").decode(), end="")
    elif args.action == "start":
        print(
            encode(
                start(
                    args.bundle, args.task, args.directory, with_tests=args.with_tests
                )
            )
        )
    else:
        result = grade(args.bundle, args.task, args.directory)
        print(encode(result))
        if not result["passed"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
