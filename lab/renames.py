import argparse
import re
import subprocess
import tempfile
from pathlib import Path

from .compatibility import compiler
from .corpus import encode
from .histories import restore
from .releases import releases
from .replay import add_jobs, checkout, ordered

KEYWORDS = {
    "region": ("area", r"(?!\s*\{)"),
    "test": ("trial", r'(?!\s*")'),
    "loop": ("ring", r"(?!\s*[({])(?!\s*$)"),
    "move": ("shift", r"(?!\s+[A-Za-z_(\[])"),
    "self": ("own", ""),
    "recur": ("again", r"(?!\s*\()"),
}
NESTED = r"(?:[^()]|\((?:[^()]|\([^()]*\))*\))*"
DEFINITION = re.compile(
    r"^(?:pub |priv )?(?:fn|test|struct|enum|const|impl) ", re.MULTILINE
)
REFUSED = re.compile(r"error: (\d+) definition\(s\) refused")


def free_keywords(text):
    text = re.sub(r"(?<![\w.#$])region\(", "bounded_region(", text)
    for word, (name, after) in KEYWORDS.items():
        bound = r"(?:\blet |\bfor |\bmut |[(,]\s*|^\s+)" + word
        if not re.search(bound + r"\b(?=\s*[:=,)]|\s+in\b)", text, re.MULTILINE):
            continue
        while re.search(rf"\b{name}\b", text):
            name += "_"
        text = re.sub(rf"\${word}\b", "$" + name, text)
        text = re.sub(
            rf'(?<![\w#@"])(?<!(?<!\.)\.){word}\b{after}',
            name,
            text,
            flags=re.MULTILINE,
        )
        text = re.sub(rf"(?<=[\w)\]])\.{word}\b(?!\s*\()", "." + name, text)
    return text


def unicode_escapes(match):
    try:
        letters = bytes.fromhex(match[0].replace("\\x", "")).decode()
    except ValueError:
        return match[0]
    return "".join(f"\\u{{{ord(letter):x}}}" for letter in letters)


def rename(text):
    text = re.sub(
        r"^([ \t]*)(pub |priv )?copy (struct|enum) ",
        lambda m: f"{m[1]}@derive(Copy)\n{m[1]}{m[2] or ''}{m[3]} ",
        text,
        flags=re.MULTILINE,
    )
    text = re.sub(
        r"@export[ \t]*\n(\s*(?:pub )?fn )(\w+)", r'@export("\2")\n\1\2', text
    )
    text = text.replace("\\$", "$$")
    text = text.replace("std.text.to_bytes(", "std.bytes.of_str(")
    text = text.replace("std.sys.Overwrite.", "std.sys.CopyOverwrite.")
    for _ in range(3):
        text = re.sub(
            rf"std\.enc\.base64_encode\(({NESTED})\)",
            r"std.enc.base64_str(\1, .Standard)",
            text,
        )
    text = re.sub(r"(?:\\x[89a-fA-F][0-9a-fA-F])+", unicode_escapes, text)
    text = re.sub(r"\bregion \{", "provide { std.mem.Arena } {", text)
    text = re.sub(r"\[([^\[\];]+); 0\]", "[]", text)
    text = free_keywords(text)
    text = re.sub(
        rf"zip\.inflate_raw\(({NESTED}?), ?([^(),]+(?:\([^()]*\))?)\)",
        r"std.compress.deflate.inflate(\1, std.compress.deflate.Options { max_out: \2 })",
        text,
    )
    return re.sub(
        r"((?:[\w.\]]|\[[^\[\]]*\]|\((?:[^()]|\([^()]*\))*\))+) as ([uif]\d+)\b",
        r"\1.to_\2()",
        text,
    )


def last_versions(rows):
    return list({repo: (repo, tag, commit) for repo, tag, commit in rows}.values())


def check_renamed(release):
    repo, tag, commit = release
    with tempfile.TemporaryDirectory() as work:
        root, store = Path(work) / "project", Path(work) / "store"
        checkout(root, repo, commit)
        definitions = 0
        for path in root.rglob("*.blood"):
            text = path.read_text()
            if path.name == "package.blood":
                text = re.sub(
                    r'Dep \{ name: "([a-z.]+)" \}',
                    r'Dep { name: "\1", source: .Blood }',
                    text,
                )
            else:
                definitions += len(DEFINITION.findall(text))
                text = rename(text)
            path.write_text(text)
        if ".Blood" in (root / "package.blood").read_text():
            subprocess.run(
                ["blood", "pkg", "lock"], cwd=root, capture_output=True, check=True
            )
        result = subprocess.run(
            ["blood", "--db", store, "--all-errors", "check"],
            cwd=root,
            text=True,
            capture_output=True,
            check=False,
            timeout=120,
        )
        found = REFUSED.search(result.stdout + result.stderr)
        return {
            "project": repo.name,
            "tag": tag,
            "commit": commit,
            "blood": compiler(),
            "definitions": definitions,
            "refused": int(found[1]) if found else None,
        }


def main():
    parser = argparse.ArgumentParser(
        description="Rename what a script can, then count the definitions Blood refuses"
    )
    parser.add_argument("archive", type=Path)
    add_jobs(parser)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        projects = Path(work) / "projects"
        entries = restore(args.archive, projects)
        rows = last_versions(releases(projects, entries))
        for row in ordered(check_renamed, rows, args.jobs):
            print(encode(row), flush=True)


if __name__ == "__main__":
    main()
