import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lab import blood
from lab.operations import changes, digest, edit, execute, sources


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


def observe(state, root, action):
    result = execute(root, action, state["files"])
    state["events"].append({"action": action, "observation": result})
    if "stdout" in result:
        print(result["stdout"])
        if result["stderr"]:
            print(result["stderr"], file=sys.stderr)
    elif "error" in result:
        print(result["error"], file=sys.stderr)
        return 1
    elif "text" in result:
        print(result["text"])
    else:
        print("\n".join(result.get("files", result.get("matches", []))))
    return result.get("status", 0)


def record(root, op, *args):
    if op in ("start", "finish") and (
        len(args) != 1 or args[0].strip().lower() in {"", "undefined", "null"}
    ):
        raise ValueError(f"{op} needs one quoted task description")
    directory = ROOT / "runs/live" / root.name
    active = directory / "active.json"
    head = git("rev-parse", "HEAD")
    if Path(git("rev-parse", "--show-toplevel")) != root:
        raise ValueError("Run from the root of the Blood repository")
    if op == "start":
        if active.exists() or git("status", "--porcelain"):
            raise ValueError("Begin on a clean commit with no active task")
        directory.mkdir(parents=True, exist_ok=True)
        initial = sources(root, 2)
        state = {
            "version": 2,
            "origin": "development",
            "project": root.name,
            "base": head,
            "compiler": blood.REVISION,
            "task": args[0],
            "initial": digest(initial),
            "events": [],
            "files": initial,
        }
        observe(state, root, {"op": "list"})
        save(active, state)
        return 0
    state = json.loads(active.read_text())
    current = sources(root, state["version"])
    for action in changes(state["files"], current):
        result = edit(state["files"], action)
        state["events"].append({"action": action, "observation": result})
    if state["files"] != current:
        raise ValueError("The recorded patch does not recover the current sources")
    if op == "finish":
        if git("status", "--porcelain") or head == state["base"]:
            raise ValueError("Commit the change before finishing")
        if git("rev-parse", "HEAD^") != state["base"]:
            raise ValueError("Record one commit per task")
        if not git(
            "diff",
            "--name-only",
            state["base"],
            head,
            "--",
            "package.blood",
            ":(glob)src/**/*.blood",
        ):
            raise ValueError("This task has no Blood changes")
        for command in ["check", "test"]:
            if observe(state, root, {"op": command}):
                save(active, state)
                return 1
        state.pop("files")
        state.update(head=head, final=digest(current), summary=args[0])
        save(directory / f"{head}.json", state)
        active.unlink()
        return 0
    if op == "read":
        path, *bounds = args
        start = int(bounds[0]) if bounds else 1
        end = int(bounds[1]) if len(bounds) > 1 else start + 99
        action = {"op": op, "path": path, "start": start, "end": end}
    elif op == "find":
        action = {"op": op, "query": args[0]}
    elif op in ("test", "run", "check"):
        action = {"op": op, "args": list(args)}
    else:
        raise ValueError(f"Unknown operation {op}")
    status = observe(state, root, action)
    save(active, state)
    return status


if __name__ == "__main__":
    sys.exit(record(Path.cwd(), *sys.argv[1:]))
