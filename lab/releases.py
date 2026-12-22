import argparse
import hashlib
import tempfile
from pathlib import Path

from . import blood
from .corpus import encode
from .histories import git, restore
from .replay import add_jobs, checkout, ordered


def releases(projects, entries):
    for entry in entries:
        repo = projects / entry["name"]
        versions = (
            (tuple(map(int, ref.removeprefix("refs/tags/v").split("."))), ref)
            for ref in entry["tags"]
        )
        for _, ref in sorted(versions):
            commit = git(repo, "rev-parse", "--verify", ref + "^{commit}")
            yield repo, ref.removeprefix("refs/tags/"), commit


def check_release(release):
    repo, tag, commit = release
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        checkout(root, repo, commit)
        (root / "build").mkdir()
        for command in ("check", "test"):
            result = blood.run(root, command, timeout=90)
            if result["status"]:
                raise ValueError(
                    f"{repo.name} {tag} failed {command}\n"
                    f"{result['stdout']}\n{result['stderr']}"
                )
        names = result["tests"]
        return {
            "project": repo.name,
            "tag": tag,
            "commit": commit,
            "transfusion": blood.REVISION,
            "tests": len(names),
            "names_sha256": hashlib.sha256(encode(names).encode()).hexdigest(),
        }


def verify(archive, jobs):
    with tempfile.TemporaryDirectory() as work:
        projects = Path(work) / "projects"
        entries = restore(archive, projects)
        if not any(entry["tags"] for entry in entries):
            raise ValueError("No version tags in this archive")
        yield from ordered(check_release, releases(projects, entries), jobs)


def main():
    parser = argparse.ArgumentParser(
        description="Check and test every version tag in a trusted history archive"
    )
    parser.add_argument("archive", type=Path)
    add_jobs(parser)
    args = parser.parse_args()
    for row in verify(args.archive, args.jobs):
        print(encode(row), flush=True)


if __name__ == "__main__":
    main()
