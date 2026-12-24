# Restore public project histories

The `blood-projects-0001.zip` release contains 24 standalone Git bundles and a manifest. Each bundle contains the full history reachable from its project’s `main` on 22 December 2026, before the move to Anomaly’s compiler, and the corresponding stable release tags. You can replay older tasks without contacting GitHub. The [recordings](README.md) and the Blood compiler are separate.

The SHA-256 of `blood-projects-0001.zip` is `dde1d3921c579f1733ba651a3df4d74d4ff7066fe1aa381ccce41122d7afbdf5`.

## Restore all projects

Use Python 3.11 or later and Git. Run these commands from the hub checkout with the downloaded ZIP in the current directory. First compare its SHA-256 with the digest published for the asset through a trusted channel. On macOS, use `shasum -a 256` for the first command.

```sh
sha256sum blood-projects-0001.zip
python3 -m lab.histories restore blood-projects-0001.zip projects-restored
git -C projects-restored/blood-etch status --short --branch
```

Choose a **new directory**. Restore checks the ZIP member names, bundle digests and advertised refs. It clones privately, compares each history with the manifest, runs `git fsck --full --strict` and checks out the files. The destination appears only after every project passes. Each checkout has `main` tracking `origin/main` and the public HTTPS origin used by `lab.corpus fetch`.

The archive’s internal checks detect damage. Someone replacing the archive could replace its manifest too. Only restore trusted releases. Restore does not run project scripts. Replay executes recorded programs with your account’s permissions, so use a disposable environment for independent verification.

After reviewing [mise.toml](../mise.toml) and installing its pinned tools, you can also use `mise run histories -- restore blood-projects-0001.zip projects-restored`. To replay the recordings against the restored repositories, run

```sh
python3 -m lab.replay --projects projects-restored data/*.jsonl.gz
```

Use recordings whose base and head commits are included in this snapshot. Fetching newer commits separately can move `origin/main`.

## Check every tagged version

The [test report](releases-0001.jsonl) covers all 364 release tags, including both ends of all [327 release pairs](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/projects-0001/release-pairs.jsonl). Transfusion passed 52,699 tests across those versions. A test that survives from one version to the next counts once per version.

To reproduce the report on trusted code, install the pinned tools with mise. Then run

```sh
mise run releases -- blood-projects-0001.zip --jobs 2 > checked.jsonl
cmp checked.jsonl data/releases-0001.jsonl
```

The command restores the archive to a temporary directory, resolves each tag to its commit, and runs `check` and `test` on a fresh copy with an empty build directory. It uses the same [verifier](../lab/blood.py) as replay and rejects empty suites. It skips browser tests and external tool comparisons. A failed command stops the run, so only compare the output if it exits successfully.

Each JSON line records a project, tag, commit, Transfusion revision, test count and a digest of the ordered test names. The digest covers the UTF-8 bytes of a compact JSON array with no trailing newline. Match `project` and `commit` with the pair’s `project` and `base` or `head` to look up either version. Download the release pairs to the current directory as `release-pairs.jsonl`. This example prints the test counts before and after each change in Firefly.

```sh
python3 - <<'PYTHON'
import json

counts = {}
with open("data/releases-0001.jsonl") as stream:
    for row in map(json.loads, stream):
        counts[row["project"], row["commit"]] = row["tests"]

with open("release-pairs.jsonl") as stream:
    for pair in map(json.loads, stream):
        name = pair["project"]
        if name == "blood-firefly":
            print(pair["after"], counts[name, pair["base"]], counts[name, pair["head"]])
PYTHON
```

A larger suite alone does not establish that the new tests catch a missing feature. The [evaluation set](EVALUATION.md) checks that separately for the held-out tasks.

## Inspect one project

After checking the asset digest, extract a single named bundle and clone it directly with Git.

```sh
unzip -n blood-projects-0001.zip blood-etch.bundle
git clone ./blood-etch.bundle etch
git -C etch tag --list
```

A direct clone keeps the bundle as its origin. Use the restore command above for GitHub remotes and full archive validation.

## Pack a snapshot

Start from fresh, trusted, complete bare clones named like `mirrors/OneNoted_blood-etch.git`. Check the expected mirror list before packing. The command includes each matching repository and refuses to replace an existing ZIP.

```sh
python3 -m lab.histories pack --mirrors mirrors --output blood-projects-0001.zip
```

Publish the printed archive SHA-256 alongside the release. Each root-level `blood-NAME.bundle` advertises `HEAD`, `refs/heads/main` and reachable `refs/tags/vMAJOR.MINOR.PATCH` releases. Other branches, local refs, hooks and configuration stay out of the bundle.

The canonical UTF-8 `manifest.json` has format `blood-histories-v1` and a sorted `repositories` list. Each entry gives the repository `name`, main commit `head`, reachable commit count `commits`, a `tags` map from full tag refs to object IDs, and the bundle’s `sha256`. Annotated tags retain their tag objects. JSON keys are sorted, separators compact and the file ends with one newline. ZIP members use stored mode because Git already compresses the objects.
