import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from lab.histories import pack, restore
from lab.releases import verify


def git(repo, *args):
    return subprocess.check_output(
        ["git", "-c", f"core.hooksPath={os.devnull}", "-C", repo, *args],
        env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"},
        text=True,
    ).strip()


def encoded(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()


class HistoriesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.archive = self.root / "public.zip"
        self.checkouts = self.root / "restored projects"
        self.mirrors = self.root / "mirrors"
        self.mirrors.mkdir()
        self.mirror = self.mirrors / "OneNoted_blood-etch.git"
        work = self.root / "source"
        git(self.root, "init", "-q", "--template=", "-b", "main", work)
        git(work, "config", "user.name", "Fixture")
        git(work, "config", "user.email", "fixture@example.org")
        (work / "app.blood").write_text("first\n")
        (work / ".gitattributes").write_text("*.blood filter=unwanted\n")
        git(work, "add", ".")
        git(work, "commit", "-qm", "Start")
        git(work, "tag", "-a", "v1.0.0", "-m", "Release")
        git(work, "tag", "local")
        git(work, "switch", "-qc", "experiment")
        (work / "private").write_text("unpublished\n")
        git(work, "add", ".")
        git(work, "commit", "-qm", "Side work")
        git(work, "tag", "v9.0.0")
        git(work, "switch", "-q", "main")
        (work / "app.blood").write_text("second\n")
        git(work, "commit", "-qam", "Finish")
        git(work, "tag", "v1.1.0")
        git(work, "tag", "v01.0.0")
        git(self.root, "clone", "-q", "--mirror", work, self.mirror)
        git(self.mirror, "config", "test.private", "local-only")

    def members(self):
        pack(self.mirrors, self.archive)
        with zipfile.ZipFile(self.archive) as z:
            return {key: z.read(key) for key in z.namelist()}

    def reject(self, files, pattern=None):
        with zipfile.ZipFile(self.archive, "w") as z:
            for name, value in files.items():
                z.writestr(name, value)
        with self.assertRaisesRegex(ValueError, pattern or "."):
            restore(self.archive, self.checkouts)
        self.assertFalse(self.checkouts.exists())

    def test_release_checks_use_each_tag_in_a_clean_tree(self):
        pack(self.mirrors, self.archive)

        def run(root, command, timeout):
            self.assertTrue((root / "build").is_dir())
            self.assertFalse((root / "private").exists())
            marker = root / "build" / "checked"
            value = (root / "app.blood").read_text().strip()
            if command == "check":
                self.assertFalse(marker.exists())
                marker.write_text(value)
                return {"status": 0}
            self.assertEqual(command, "test")
            self.assertEqual(marker.read_text(), value)
            return {"status": 0, "tests": [value]}

        with patch("lab.releases.blood.run", side_effect=run):
            actual = list(verify(self.archive, 2))
            self.assertEqual(actual, list(verify(self.archive, 1)))
        self.assertEqual([r["tag"] for r in actual], ["v1.0.0", "v1.1.0"])
        for row, name in zip(actual, ["first", "second"], strict=True):
            self.assertEqual(
                row["commit"], git(self.mirror, "rev-parse", row["tag"] + "^{commit}")
            )
            self.assertEqual(row["tests"], 1)
            self.assertEqual(
                row["names_sha256"],
                hashlib.sha256(json.dumps([name]).encode()).hexdigest(),
            )

    def test_release_failure_names_the_version_and_stops_the_report(self):
        pack(self.mirrors, self.archive)
        failure = {"status": 1, "stdout": "", "stderr": "bad operand"}
        for step in ["check", "test"]:
            out = [failure] if step == "check" else [{"status": 0}, failure]
            with (
                patch("lab.releases.blood.run", side_effect=out),
                self.assertRaisesRegex(ValueError, f"blood-etch v1.0.0 failed {step}"),
            ):
                list(verify(self.archive, 1))

    def test_release_checks_require_version_tags(self):
        git(self.mirror, "tag", "-d", "v1.0.0", "v1.1.0")
        pack(self.mirrors, self.archive)
        with self.assertRaisesRegex(ValueError, "No version tags"):
            list(verify(self.archive, 1))

    def test_roundtrip_reproducible_direct_clone_and_tracking(self):
        files = self.members()
        archive2 = self.root / "second.zip"
        pack(self.mirrors, archive2)
        self.assertEqual(self.archive.read_bytes(), archive2.read_bytes())
        self.assertEqual(set(files), {"manifest.json", "blood-etch.bundle"})
        head = git(self.mirror, "rev-parse", "HEAD")
        tags = {
            "refs/tags/v1.0.0": git(self.mirror, "rev-parse", "v1.0.0"),
            "refs/tags/v1.1.0": head,
        }
        descriptor = {
            "name": "blood-etch",
            "head": head,
            "commits": 2,
            "tags": tags,
            "sha256": hashlib.sha256(files["blood-etch.bundle"]).hexdigest(),
        }
        self.assertEqual(
            files["manifest.json"],
            encoded({"format": "blood-histories-v1", "repositories": [descriptor]}),
        )
        bundle = self.root / "input.bundle"
        bundle.write_bytes(files["blood-etch.bundle"])
        git(self.root, "clone", "-q", bundle, "direct")
        self.assertEqual(git(self.root / "direct", "rev-parse", "HEAD"), head)
        hook = self.root / "global"
        marker = self.root / "executed"
        hook.write_text(f'[filter "unwanted"]\n\tsmudge = touch {marker}\n')
        with patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(hook)}):
            restore(self.archive, self.checkouts)
        self.assertFalse(marker.exists())
        repo = self.checkouts / "blood-etch"
        self.assertEqual((repo / "app.blood").read_text(), "second\n")
        self.assertEqual(git(repo, "show", "HEAD~1:app.blood"), "first")
        self.assertEqual(
            git(repo, "status", "--porcelain", "--branch"), "## main...origin/main"
        )
        self.assertEqual(
            git(repo, "remote", "get-url", "origin"),
            "https://github.com/OneNoted/blood-etch.git",
        )
        self.assertEqual(git(repo, "rev-parse", "origin/main"), head)
        self.assertEqual(git(repo, "tag").splitlines(), ["v1.0.0", "v1.1.0"])
        self.assertEqual(git(repo, "cat-file", "-t", "v1.0.0"), "tag")
        self.assertEqual(git(repo, "fsck", "--strict", "--full"), "")
        self.assertNotIn("local-only", (repo / ".git/config").read_text())
        self.assertNotIn(
            git(self.mirror, "rev-parse", "experiment"), git(repo, "rev-list", "--all")
        )

    def test_missing_extra_traversal_and_link_members(self):
        files = self.members()
        self.reject({"manifest.json": files["manifest.json"]})
        for item in [
            "../escaped",
            "/escape",
            "a\\b",
            "blood-etch/.git/config",
            "extra.bundle",
        ]:
            with self.subTest(path=item):
                self.reject({**files, item: b""})
        self.assertFalse((self.root / "escaped").exists())
        link = zipfile.ZipInfo("blood-etch.bundle")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.reject({"manifest.json": files["manifest.json"], link: b"../escaped"})

    def test_duplicate_zip_members_and_duplicate_repository_records(self):
        files = self.members()
        with zipfile.ZipFile(self.archive, "a") as z, self.assertWarns(UserWarning):
            z.writestr("manifest.json", files["manifest.json"])
        with self.assertRaises(ValueError):
            restore(self.archive, self.checkouts)
        manifest = json.loads(files["manifest.json"])
        manifest["repositories"] *= 2
        self.reject({**files, "manifest.json": encoded(manifest)})

    def test_malformed_metadata_and_wrong_git_identity(self):
        files = self.members()
        for bad in [
            b"{}",
            b"null",
            b"{",
            b'{"format":"blood-histories-v1","repositories":[]}',
        ]:
            self.reject({**files, "manifest.json": bad})
        for key, value in [
            ("name", "../sibling"),
            ("head", "1" * 40),
            ("tags", {}),
            ("tags", {"refs/heads/side": "1" * 40}),
            ("tags", None),
            ("commits", 1),
            ("sha256", "0" * 64),
        ]:
            with self.subTest(field=key, value=value):
                manifest = json.loads(files["manifest.json"])
                manifest["repositories"][0][key] = value
                self.reject({**files, "manifest.json": encoded(manifest)})

    def test_correct_hash_cannot_authorize_extra_refs_or_invalid_objects(self):
        files = self.members()
        other = self.root / "extra.bundle"
        git(self.mirror, "bundle", "create", other, "--all")
        for raw in [other.read_bytes(), files["blood-etch.bundle"][:-15]]:
            manifest = json.loads(files["manifest.json"])
            manifest["repositories"][0]["sha256"] = hashlib.sha256(raw).hexdigest()
            self.reject({"manifest.json": encoded(manifest), "blood-etch.bundle": raw})

    def test_failure_after_an_earlier_clone_leaves_no_destination(self):
        shutil.copytree(self.mirror, self.mirrors / "OneNoted_blood-spruce.git")
        files = self.members()
        before = set(self.root.iterdir())
        files["blood-spruce.bundle"] += b"extra"
        self.reject(files, "SHA-256 mismatch")
        self.assertEqual(set(self.root.iterdir()), before)

    def test_prefix_order_and_a_repository_without_releases(self):
        extra = self.mirrors / "OneNoted_blood-etch-next.git"
        shutil.copytree(self.mirror, extra)
        git(extra, "tag", "-d", "v1.0.0", "v1.1.0")
        entries = pack(self.mirrors, self.archive)
        self.assertEqual(
            [e["name"] for e in entries], ["blood-etch", "blood-etch-next"]
        )
        self.assertEqual(entries[1]["tags"], {})
        self.assertEqual(restore(self.archive, self.checkouts), entries)
        self.assertEqual(git(self.checkouts / "blood-etch-next", "tag"), "")

    def test_shallow_source_rejected_without_partial_zip(self):
        other = self.root / "shallow"
        other.mkdir()
        git(
            self.root,
            "clone",
            "-q",
            "--bare",
            "--depth=1",
            self.mirror.as_uri(),
            other / self.mirror.name,
        )
        with self.assertRaisesRegex(ValueError, "shallow"):
            pack(other, self.archive)
        self.assertFalse(self.archive.exists())

    def test_reject_existing_destinations_and_wrong_default_branch(self):
        self.members()
        original = self.archive.read_bytes()
        with self.assertRaises(FileExistsError):
            pack(self.mirrors, self.archive)
        self.assertEqual(self.archive.read_bytes(), original)
        self.checkouts.mkdir()
        with self.assertRaises(FileExistsError):
            restore(self.archive, self.checkouts)
        self.checkouts.rmdir()
        self.checkouts.symlink_to(self.root / "missing")
        with self.assertRaises(FileExistsError):
            restore(self.archive, self.checkouts)
        git(self.mirror, "symbolic-ref", "HEAD", "refs/heads/experiment")
        with self.assertRaisesRegex(ValueError, "main"):
            pack(self.mirrors, self.root / "failure.zip")
        self.assertFalse((self.root / "failure.zip").exists())

    def test_cli_reports_a_bad_zip_without_a_traceback(self):
        self.archive.write_bytes(b"bad")
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "lab.histories",
                "restore",
                self.archive,
                self.checkouts,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("zip", proc.stderr.lower())
        self.assertNotIn("Traceback", proc.stderr)
        self.assertFalse(self.checkouts.exists())
