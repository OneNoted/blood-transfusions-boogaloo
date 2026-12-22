# Restore public project histories

The `blood-projects-0001.zip` release contains 24 standalone Git bundles and a manifest. Each bundle contains the full history reachable from its project’s published `main` and the corresponding stable release tags. You can replay older tasks without contacting GitHub. The [recordings](README.md) and the Blood compiler are separate.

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
