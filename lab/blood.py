import os
import re
import subprocess
import tomllib
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = tomllib.loads((ROOT / "mise.toml").read_text())["tools"]
REVISION = TOOLS["cargo:AfkaraLP/transfusion"]["version"].removeprefix("rev:")


@cache
def binary():
    return Path(
        subprocess.check_output(
            ["mise", "which", "transfusion"], cwd=ROOT, text=True
        ).strip()
    )


SUITE = re.compile(r"ok passed=([1-9][0-9]*) failed=0")
PASS = re.compile(r"^PASS (.*) \((.*?\.blood)\) [0-9.]+s$", re.MULTILINE)


def run(root, command, *args, timeout=20):
    if command not in ("check", "test", "run"):
        raise ValueError(f"Unknown command {command}")
    env = {"PATH": os.defpath, "HOME": str(Path.home()), "LC_ALL": "C", "TZ": "UTC"}
    if command == "test":
        env["BLOOD_VERBOSE"] = "1"
    result = subprocess.run(
        [binary(), command, *args],
        cwd=root,
        env=env,
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        check=False,
        timeout=timeout,
    )
    out = result.stdout.replace(str(root) + "/", "")
    err = result.stderr.replace(str(root) + "/", "")
    response = {"status": result.returncode, "stdout": out, "stderr": err}
    if command != "test":
        return response
    passed = PASS.findall(out)
    ran = [line[4:] for line in err.splitlines() if line.startswith("RUN ")]
    summary = SUITE.fullmatch(out.strip().split("\n")[-1])
    if result.returncode == 0:
        if (
            not summary
            or int(summary[1]) != len(passed)
            or ran != [name for name, _ in passed]
        ):
            raise ValueError("Transfusion did not run a nonempty, matching test suite")
        if any(s.startswith("  compile: ") for s in err.splitlines()):
            raise ValueError(err)
    response["tests"] = ran
    response["stdout"] = PASS.sub("", out).strip()
    response["stderr"] = "\n".join(
        s for s in err.splitlines() if not s.startswith("RUN ")
    )
    return response
