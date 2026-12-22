import argparse
import hashlib
import io
import zipfile
from collections import defaultdict
from pathlib import Path

from .context import add_context
from .corpus import chat, encode, validate
from .replay import records
from .tool_schema import TOOLS


def training_calls(events):
    if len(events) < 4 or [step["action"] for step in events[-2:]] != [
        {"op": "check"},
        {"op": "test"},
    ]:
        return events
    for earlier, final in zip(events[-4:-2], events[-2:]):
        if (
            earlier["action"] not in (final["action"], {**final["action"], "args": []})
            or earlier["observation"] != final["observation"]
            or final["observation"]["status"] != 0
        ):
            return events
    return events[:-4] + events[-2:]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def divide(rows, validation, test):
    if not validation or not test or validation & test:
        raise ValueError("Choose disjoint, nonempty validation and test projects")
    groups = defaultdict(list)
    projects = set()
    seen = set()
    patches = {}
    for row in rows:
        validate(row, seen)
        name = row["project"]
        projects.add(name)
        split = (
            "validation" if name in validation else "test" if name in test else "train"
        )
        patch = [
            e["action"]
            for e in row["events"]
            if e["action"]["op"] in ("create", "edit", "remove")
        ]
        if not patch:
            raise ValueError("Task contains no edits")
        key = sha(encode(patch).encode())
        if patches.setdefault(key, split) != split:
            raise ValueError("Identical patch appears in more than one split")
        groups[split].append(row)
    unknown = (validation | test) - projects
    if unknown:
        raise ValueError(f"Unknown projects {sorted(unknown)}")
    if not groups.get("train"):
        raise ValueError("No training projects remain")
    return groups


def lines(rows):
    return b"".join(encode(r).encode() + b"\n" for r in rows)


def training_part(name, group, index, context_from, compact_tests):
    output = io.BytesIO()
    for i, row in enumerate(sorted(group, key=lambda r: (r["head"], r["project"])), 1):
        events = training_calls(row["events"])
        sample = chat({**row, "events": events}, compact_tests=compact_tests)
        context = {}
        if context_from is not None:
            context["context"] = add_context(sample, row, context_from)
        line = encode({**sample, "tools": TOOLS}).encode()
        output.write(line + b"\n")
        index.append(
            {
                **context,
                "project": row["project"],
                "base": row["base"],
                "head": row["head"],
                "split": name,
                "line": i,
                "sha256": sha(line),
                "bytes": len(line),
                "calls": len(events),
                "source_calls": len(row["events"]),
                "failed_runs": sum(
                    bool(e["observation"].get("status")) for e in events
                ),
            }
        )
    return output.getvalue()


def build(rows, output, validation, test, *, context_from=None, compact_tests=False):
    if output.exists():
        raise FileExistsError(output)
    if output.suffix != ".zip":
        raise ValueError("Choose a .zip output")
    groups = divide(rows, validation, test)
    index = []
    splits = {}
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:

        def add(filename, payload):
            archive.writestr(
                zipfile.ZipInfo(filename), payload, compress_type=zipfile.ZIP_DEFLATED
            )

        for name in ("train", "validation", "test"):
            group = groups[name]
            payload = training_part(name, group, index, context_from, compact_tests)
            add(f"{name}.jsonl", payload)
            splits[name] = {
                "records": len(group),
                "projects": sorted({r["project"] for r in group}),
                "sha256": sha(payload),
            }
        listing = lines(index)
        add("index.jsonl", listing)
        manifest = {
            "version": 1,
            "records": len(index),
            "splits": splits,
            "index_sha256": sha(listing),
        }
        if context_from is not None:
            manifest["context"] = "base-excerpts"
        if compact_tests:
            manifest["test_reports"] = "compact-success"
        add("manifest.json", encode(manifest).encode() + b"\n")
    with output.open("xb") as target:
        target.write(stream.getbuffer())
    return manifest


def main():
    parser = argparse.ArgumentParser(
        description="Build project-disjoint chat splits from verified recordings"
    )
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--validation", required=True, action="append")
    parser.add_argument("--test", required=True, action="append")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--context-from",
        type=Path,
        metavar="PROJECTS",
        help="Include missing pre-edit source excerpts from local Git repositories",
    )
    parser.add_argument(
        "--compact-tests",
        action="store_true",
        help="Replace test names with a count when the whole suite passes",
    )
    args = parser.parse_args()
    rows = (row for path in args.files for row in records(path))
    print(
        encode(
            build(
                rows,
                args.output,
                set(args.validation),
                set(args.test),
                context_from=args.context_from,
                compact_tests=args.compact_tests,
            )
        )
    )


if __name__ == "__main__":
    main()
