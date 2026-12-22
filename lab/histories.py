"""Pack or restore complete public Blood Git histories without a network connection."""

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile
from pathlib import Path

MAIN = "refs/heads/main"
NAME = re.compile(r"blood-[a-z0-9]+(?:-[a-z0-9]+)*")
VERSION = r"(?:0|[1-9][0-9]*)"
RELEASE = re.compile(rf"refs/tags/v{VERSION}\.{VERSION}\.{VERSION}")
FORMAT = "blood-histories-v1"


def git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CEILING_DIRECTORIES=str(repo.resolve().parent),
        GIT_ALLOW_PROTOCOL="file",
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_NO_LAZY_FETCH="1",
        GIT_TERMINAL_PROMPT="0",
        LC_ALL="C",
    )
    result = subprocess.run(
        [
            "git",
            "-c",
            f"core.hooksPath={os.devnull}",
            "-c",
            "pack.threads=1",
            "-c",
            "index.threads=1",
            "-C",
            repo,
            *args,
        ],
        env=env,
        check=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode:
        raise ValueError(f"{repo.name}: git {args[0]} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest(entries):
    data = {"format": FORMAT, "repositories": entries}
    return (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()


def history(repo, name):
    if git(repo, "symbolic-ref", "HEAD") != MAIN:
        raise ValueError(f"{name}: HEAD must point to {MAIN}")
    if git(repo, "rev-parse", "--is-shallow-repository") != "false":
        raise ValueError(f"{name}: shallow history")
    tags = {}
    refs = git(
        repo,
        "for-each-ref",
        "--merged=" + MAIN,
        "--format=%(objectname) %(refname)",
        "refs/tags",
    )
    for line in refs.splitlines():
        oid, ref = line.split(" ", 1)
        if RELEASE.fullmatch(ref):
            tags[ref] = oid
    return {
        "name": name,
        "head": git(repo, "rev-parse", "--verify", MAIN + "^{commit}"),
        "commits": int(git(repo, "rev-list", "--count", MAIN)),
        "tags": tags,
    }


def check_refs(bundle, entry):
    tags = entry.get("tags")
    if not isinstance(tags, dict) or not all(RELEASE.fullmatch(ref) for ref in tags):
        raise ValueError(f"{bundle.name}: invalid release tags")
    for oid in (entry.get("head"), *tags.values()):
        if not isinstance(oid, str) or not re.fullmatch("[0-9a-f]{40}", oid):
            raise ValueError(f"{bundle.name}: invalid Git object ID")
    refs = {"HEAD": entry["head"], MAIN: entry["head"], **entry["tags"]}
    expected = sorted(f"{oid} {ref}" for ref, oid in refs.items())
    actual = git(bundle.parent, "bundle", "list-heads", bundle.name).splitlines()
    if sorted(actual) != expected:
        raise ValueError(f"{bundle.name}: unexpected bundle references")


def fresh(path):
    if os.path.lexists(path):
        raise FileExistsError(f"Destination already exists: {path}")


def pack(mirrors, output):
    fresh(output)
    if output.suffix != ".zip":
        raise ValueError("Choose a .zip output")
    repos = sorted(mirrors.glob("OneNoted_blood-*.git"), key=lambda repo: repo.stem)
    if not repos:
        raise ValueError(f"No public Blood mirrors in {mirrors}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        folder = Path(tmp).resolve()
        archive = folder / "histories.zip"
        entries = []
        with zipfile.ZipFile(archive, "x") as z:
            for repo in repos:
                name = repo.stem.removeprefix("OneNoted_")
                if not NAME.fullmatch(name) or not repo.is_dir() or repo.is_symlink():
                    raise ValueError(f"Invalid mirror: {repo}")
                if git(repo, "rev-parse", "--is-bare-repository") != "true":
                    raise ValueError(f"Expected a bare mirror: {repo}")
                entry = history(repo, name)
                bundle = folder / f"{name}.bundle"
                git(
                    repo,
                    "bundle",
                    "create",
                    "--version=2",
                    bundle,
                    "HEAD",
                    MAIN,
                    *sorted(entry["tags"]),
                )
                check_refs(bundle, entry)
                entry["sha256"] = digest(bundle)
                entries.append(entry)
                with (
                    bundle.open("rb") as src,
                    z.open(zipfile.ZipInfo(bundle.name), "w") as dst,
                ):
                    shutil.copyfileobj(src, dst)
                bundle.unlink()
            z.writestr(zipfile.ZipInfo("manifest.json"), manifest(entries))
        os.link(archive, output)
    return entries


def inventory(z):
    members = z.infolist()
    paths = set()
    for item in members:
        mode = stat.S_IFMT(item.external_attr >> 16)
        if (
            item.orig_filename != item.filename
            or item.filename in paths
            or mode not in (0, stat.S_IFREG)
            or item.flag_bits & ~0x808
            or item.compress_type != zipfile.ZIP_STORED
            or item.file_size != item.compress_size
        ):
            raise ValueError(f"Unexpected ZIP entry: {item.filename!r}")
        paths.add(item.filename)
    if "manifest.json" not in paths or z.getinfo("manifest.json").file_size > 1048576:
        raise ValueError("Expected manifest.json of at most 1 MiB")
    raw = z.read("manifest.json")
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("Unsupported history manifest")
    entries = data.get("repositories")
    if not isinstance(entries, list) or not entries or raw != manifest(entries):
        raise ValueError("Expected a canonical nonempty history manifest")
    names = []
    for entry in entries:
        name = entry.get("name") if isinstance(entry, dict) else None
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ValueError("Invalid repository name")
        names.append(name)
    if names != sorted(set(names)) or paths != {
        "manifest.json",
        *(f"{n}.bundle" for n in names),
    }:
        raise ValueError(
            "Expected unique sorted repositories and exactly their bundles"
        )
    return entries


def unpack_one(z, folder, staging, entry):
    name = entry["name"]
    bundle = folder / f"{name}.bundle"
    with z.open(bundle.name) as src, bundle.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    if digest(bundle) != entry.get("sha256"):
        raise ValueError(f"{name}: SHA-256 mismatch")
    check_refs(bundle, entry)
    repo = staging / name
    git(
        folder,
        "clone",
        "--quiet",
        "--template=",
        "--no-checkout",
        "--branch=main",
        bundle,
        repo,
    )
    actual = history(repo, name)
    actual["sha256"] = entry["sha256"]
    if manifest([actual]) != manifest([entry]):
        raise ValueError(f"{name}: manifest does not match Git history")
    if git(repo, "fsck", "--full", "--strict", "--unreachable", "--no-reflogs"):
        raise ValueError(f"{name}: unreachable objects")
    if (
        git(repo, "rev-parse", "--symbolic-full-name", "main@{upstream}")
        != "refs/remotes/origin/main"
        or git(repo, "rev-parse", "origin/main") != actual["head"]
    ):
        raise ValueError(f"{name}: invalid tracking branch")
    git(repo, "remote", "set-url", "origin", f"https://github.com/OneNoted/{name}.git")
    git(repo, "reset", "--quiet", "--hard", "HEAD")
    bundle.unlink()


def restore(archive, target):
    fresh(target)
    with zipfile.ZipFile(archive) as z:
        entries = inventory(z)
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            folder = Path(tmp).resolve()
            staging = folder / "projects"
            staging.mkdir()
            for entry in entries:
                unpack_one(z, folder, staging, entry)
            fresh(target)
            staging.rename(target)
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    package = commands.add_parser(
        "pack", help="Bundle public main histories and release tags"
    )
    package.add_argument("--mirrors", type=Path, required=True)
    package.add_argument("--output", type=Path, required=True)
    checkout = commands.add_parser(
        "restore", help="Check bundles and create a fresh checkout directory"
    )
    checkout.add_argument("archive", type=Path)
    checkout.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "pack":
            entries = pack(args.mirrors, args.output)
            print(f"{digest(args.output)}  {args.output}")
        else:
            entries = restore(args.archive, args.directory)
    except (OSError, ValueError, RecursionError, zipfile.BadZipFile) as exc:
        parser.error(str(exc))
    print(
        f"{len(entries)} repositories, {sum(e['commits'] for e in entries)} commits, "
        f"{sum(len(e['tags']) for e in entries)} release tags"
    )


if __name__ == "__main__":
    main()
