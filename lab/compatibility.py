import argparse
import re
import subprocess
import tempfile
from collections import Counter
from functools import cache
from pathlib import Path

from .corpus import encode
from .histories import restore
from .releases import releases
from .replay import add_jobs, checkout, ordered

REFUSAL = re.compile(
    r"^\[\w+\] (?:rejected|unsupported) (\w+).* at (\S+\.blood):\d+:\d+",
    re.MULTILINE,
)


@cache
def compiler():
    result = subprocess.run(
        ["blood", "--version"], text=True, capture_output=True, check=True
    )
    return result.stdout.strip()


def refusals(output):
    found = REFUSAL.findall(output)
    codes = Counter(code for code, _ in found)
    return dict(sorted(codes.items())), len({path for _, path in found})


def check_release(release):
    repo, tag, commit = release
    with tempfile.TemporaryDirectory() as work:
        root, store = Path(work) / "project", Path(work) / "store"
        checkout(root, repo, commit)
        result = subprocess.run(
            ["blood", "--db", store, "--all-errors", "check"],
            cwd=root,
            text=True,
            capture_output=True,
            check=False,
            timeout=120,
        )
        codes, files = refusals(result.stdout + result.stderr)
        return {
            "project": repo.name,
            "tag": tag,
            "commit": commit,
            "blood": compiler(),
            "accepted": result.returncode == 0,
            "files": sum(1 for _ in root.rglob("*.blood")),
            "refused_files": files,
            "refusals": codes,
        }


def verify(archive, jobs):
    with tempfile.TemporaryDirectory() as work:
        projects = Path(work) / "projects"
        entries = restore(archive, projects)
        yield from ordered(check_release, releases(projects, entries), jobs)


def main():
    parser = argparse.ArgumentParser(
        description="Check every version tag with the installed Blood compiler"
    )
    parser.add_argument("archive", type=Path)
    add_jobs(parser)
    args = parser.parse_args()
    for row in verify(args.archive, args.jobs):
        print(encode(row), flush=True)


if __name__ == "__main__":
    main()
