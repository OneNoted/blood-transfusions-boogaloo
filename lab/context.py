import re
from collections import defaultdict

from .corpus import PRIVATE
from .operations import digest, edit, execute
from .replay import tree


def visible_lines(files, action, observation):
    if execute(None, action, files) != observation:
        raise ValueError("Source observation does not match the recorded revision")
    if action["op"] == "read":
        for line in observation.get("text", "").splitlines():
            yield action["path"], int(line.partition(" ")[0])
    else:
        for match in observation["matches"]:
            path, number = re.match(r"^(.+?):(\d+) ", match).groups()
            yield path, int(number)


def windows(path, needed, length):
    start = end = 0
    for number in sorted(needed):
        left = max(1, number - 3)
        if left > end + 1 and start:
            yield {"path": path, "start": start, "end": end}
            start = left
        start = start or left
        end = min(length, number + 3)
    if start:
        yield {"path": path, "start": start, "end": end}


def excerpts(base, events, final=None):
    files = base.copy()
    missing = defaultdict(set)
    origins = {}
    counts = {"replaced": 0, "missing": 0, "spans": []}

    def lines(path):
        if path not in origins:
            origins[path] = list(range(1, len(files[path].splitlines()) + 1))
        return origins[path]

    for event in events:
        action = event["action"]
        op = action["op"]
        if op in ("read", "find"):
            for path, number in visible_lines(files, action, event["observation"]):
                lines(path)[number - 1] = None
        elif op in ("create", "edit", "remove"):
            path = action["path"]
            if op == "create":
                if not isinstance(action["text"], str):
                    raise ValueError("Binary changes need the standard export")
                origins[path] = [None] * len(action["text"].splitlines())
            else:
                hunks = (
                    action["hunks"]
                    if op == "edit"
                    else [{"line": 1, "old": action["old"], "new": ""}]
                )
                if not isinstance(files[path], str):
                    raise ValueError("Binary changes need the standard export")
                current = lines(path)
                for hunk in reversed(hunks):
                    start = hunk["line"] - 1
                    old = hunk["old"].splitlines()
                    end = start + len(old)
                    for origin, text in zip(current[start:end], old, strict=True):
                        if text.strip():
                            counts["replaced"] += 1
                            counts["missing"] += int(origin is not None)
                        if origin is not None:
                            missing[path].add(origin)
                    current[start:end] = [None] * len(hunk["new"].splitlines())
            edit(files, action)

    if final is not None and digest(files) != final:
        raise ValueError("Edited files differ from recorded final checksum")
    parts = []
    for path in sorted(missing):
        source = base[path].splitlines()
        for span in windows(path, missing[path], len(source)):
            counts["spans"].append(span)
            parts.append(
                path
                + "\n"
                + "\n".join(
                    f"{i} {source[i - 1]}"
                    for i in range(span["start"], span["end"] + 1)
                )
            )
    text = "\n\n".join(parts)
    if PRIVATE.search(text):
        raise ValueError("Potential private content in the starting source")
    return text, counts


def add_context(sample, row, projects):
    base = tree(projects / row["project"], row, "base", "initial", recorded_only=True)
    text, index = excerpts(base, row["events"], row["final"])
    if text:
        sample["messages"][0]["content"] += (
            "\n\nStarting source excerpts with original line numbers\n\n" + text
        )
    return index
