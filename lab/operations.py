import base64
import difflib
import hashlib
import json
import re

from . import blood

INPUTS = ("examples", "fixtures")


def contents(data):
    try:
        return data.decode()
    except UnicodeDecodeError:
        return {"base64": base64.b64encode(data).decode("ascii")}


def sources(root, version=1):
    paths = [root / "package.blood", *sorted((root / "src").rglob("*.blood"))]
    if version == 2:
        for folder in INPUTS:
            paths.extend(sorted((root / folder).rglob("*")))
    files = {}
    for p in paths:
        if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
            raise ValueError(f"Invalid source path: {p}")
        if p.is_file():
            files[p.relative_to(root).as_posix()] = contents(p.read_bytes())
    return files


def digest(files):
    blob = json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def changes(before, after):
    for path in sorted(before.keys() | after.keys()):
        if before.get(path) == after.get(path):
            continue
        if path not in after:
            yield {"op": "remove", "path": path, "old": before[path]}
            continue
        if path not in before:
            yield {"op": "create", "path": path, "text": after[path]}
            continue
        if not isinstance(before[path], str) or not isinstance(after[path], str):
            yield {"op": "remove", "path": path, "old": before[path]}
            yield {"op": "create", "path": path, "text": after[path]}
            continue
        old = before[path].splitlines(True)
        new = after[path].splitlines(True)
        matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
        hunks = []
        for group in matcher.get_grouped_opcodes(n=1):
            _, start, _, left, _ = group[0]
            _, _, end, _, right = group[-1]
            hunks.append(
                {
                    "line": start + 1,
                    "old": "".join(old[start:end]),
                    "new": "".join(new[left:right]),
                }
            )
        yield {"op": "edit", "path": path, "hunks": hunks}


def edit(files, action):
    path = action["path"]
    parts = path.split("/")
    is_input = (
        len(parts) > 1
        and parts[0] in INPUTS
        and all(part not in ("", ".", "..") and "\\" not in part for part in parts)
    )
    if (
        not is_input
        and path != "package.blood"
        and not re.fullmatch(r"src/(?:[\w-]+/)*[\w-]+\.blood", path)
    ):
        raise ValueError(f"Not a source path: {path}")
    if action["op"] == "create":
        if path in files:
            raise ValueError(f"File exists: {path}")
        files[path] = action["text"]
    elif action["op"] == "remove":
        if files[path] != action["old"]:
            raise ValueError(f"Changed file: {path}")
        del files[path]
    elif action["op"] == "edit":
        if not isinstance(files[path], str):
            raise ValueError("Binary files require remove and create")
        lines = files[path].splitlines(True)
        end = len(lines)
        for hunk in reversed(action["hunks"]):
            i = hunk["line"] - 1
            old = hunk["old"].splitlines(True)
            if i < 0 or i + len(old) > end or lines[i : i + len(old)] != old:
                raise ValueError(f"Edit does not match {path}:{i + 1}")
            lines[i : i + len(old)] = hunk["new"].splitlines(True)
            end = i
        files[path] = "".join(lines)
    else:
        raise ValueError("Unknown edit")
    return {"changed": path}


def execute(root, action, files=None):
    if files is None:
        files = sources(root)
    op = action["op"]
    if op in ("check", "run", "test"):
        return blood.run(root, op, *action.get("args", []))
    if op == "read":
        if action["path"] not in files:
            return {"error": "Source file not found"}
        if not isinstance(files[action["path"]], str):
            return {"error": "Binary file"}
        start = action["start"]
        lines = files[action["path"]].splitlines()
        return {
            "text": "\n".join(
                f"{i + 1} {line}"
                for i, line in enumerate(lines)
                if start <= i + 1 <= action["end"]
            )
        }
    if op == "find":
        matches = []
        for path, text in sorted(files.items()):
            if not isinstance(text, str):
                continue
            for i, line in enumerate(text.splitlines(), 1):
                if action["query"] in line:
                    matches.append(f"{path}:{i} {line}")
        return {"matches": matches[:40], "total": len(matches)}
    if op == "list":
        return {"files": sorted(files)}
    result = edit(files, action)
    target = root / action["path"]
    if target.is_symlink() or not target.resolve().is_relative_to(root.resolve()):
        raise ValueError("Invalid source destination")
    if op == "remove":
        target.unlink()
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        content = files[action["path"]]
        data = (
            content.encode()
            if isinstance(content, str)
            else base64.b64decode(content["base64"], validate=True)
        )
        target.write_bytes(data)
    return result
