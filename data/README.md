# Blood development recordings

Each compressed JSONL line captures one task from a clean Git commit through a tested change. The project name identifies a repository under [OneNoted](https://github.com/OneNoted). `base` and `head` give the two commits. Keep those fields when you build a split so a project's later work cannot leak into its own evaluation.

## Inspect or convert

From the repository root, use Python 3.11 or newer. These two commands only read the recordings. They work without a compiler or network connection.

```sh
python3 -m lab.corpus stats data/*.jsonl.gz
python3 -m lab.corpus chat data/*.jsonl.gz > training.jsonl
```

The chat export starts with the task. Each assistant tool call has a function name, a JSON argument string and a matching tool response. The final assistant message summarizes the change. The converter keeps failed attempts. The prompt contains just the task. Commit IDs and digests stay in the original records. To train on tool use, supervise the assistant messages and mask observations and prompts according to your trainer's chat template.

An episode records the commands issued through the [recorder](../RECORDING.md). It represents source changes between those commands as patches. An editor can make several changes between observations. A recording covers the resulting edits, selected reads and program executions. It omits private conversations, hidden reasoning, unrelated shell commands and editor keystrokes.

## Hold out entire projects

The change in one task can become the starting point for the next. To evaluate on unseen projects, keep a repository's entire history in a single split. Use Python 3.11 or newer from the repository root.

```sh
python3 -m lab.dataset --validation blood-galley --test blood-nightjar --output blood.zip data/*.jsonl.gz
```

This puts every Galley task in validation and every Nightjar task in test. The remaining projects form the training set. Repeat either flag to reserve more projects. The builder rejects unknown names, overlapping groups, duplicate tasks and identical edit sequences across groups. It refuses to overwrite a file.

Unzip the archive and load `train.jsonl`, `validation.jsonl` or `test.jsonl`. Each line contains a conversation and nine function definitions. Only the assistant messages should contribute to the supervised loss. The tool responses provide context. Choose a chat template that supports function calls and JSON arguments.

The recorder verifies each change at submission. When the preceding two calls already performed the same successful check and test with identical results, this export keeps one pair. It preserves failed commands and intervening edits. The regular `lab.corpus chat` command retains every recorded call.

`manifest.json` lists the projects, counts and SHA-256 digest of each JSONL file. `index.jsonl` maps each one-based line number within a split to its repository and commits. Its per-line digest and byte length exclude the trailing newline. Compare `source_calls` with `calls` to see which examples had a duplicate verification pair. The index stays outside the model input.

To rebuild the same splits after adding data, keep the same project assignments and pass all the original batches as well. Loading the full chat export into training would put held-out tasks back into the training set.

To measure a new implementation on held-out tasks, see [Grade a fresh implementation](EVALUATION.md). The exercises are drawn from the existing recordings.

To prepare token IDs and labels with a local chat template, see [Keep whole conversations](TOKENS.md).

## Shorten successful test reports

A project can run hundreds of tests after each edit. If the names of passing tests crowd out useful code, add `--compact-tests` to the dataset command.

```sh
python3 -m lab.dataset --compact-tests --validation blood-galley --test blood-nightjar --output compact.zip data/*.jsonl.gz
```

This replaces the `tests` list with its length in `passed` on a successful test run. The status, standard output and standard error stay intact. Every failed run retains the original test names and diagnostics. The manifest identifies this setting with `"test_reports":"compact-success"`. The [interactive evaluation driver](EVALUATION.md#use-the-training-tools) accepts the same flag.

You can combine this option with `--context-from projects`. Pick one representation per task. If you have a context limit, count tokens **after** applying the target model's chat template. Avoid cutting off the last tool call or final answer to make a task fit.

## Supply the old code with a task

The standard export starts with the task alone. Some edits depend on code that was visible in the editor but never appeared in a recorded read. To train on editing with files already open, use the optional archive whose name ends in `-context.zip`. It includes exactly the same examples and splits. Pick one version of each example.

```sh
python3 -m lab.corpus fetch data/*.jsonl.gz
python3 -m lab.dataset --context-from projects --validation blood-galley --test blood-nightjar --output blood-context.zip data/*.jsonl.gz
```

The contextual export appends numbered source excerpts to the user message when a patch would otherwise refer to unseen lines. It reads those excerpts from the starting Git commit and checks its recorded digest. Every assistant message, tool response and tool definition stays identical to the standard split. For example, if an edit inserted two lines before a later patch at line 19, the excerpt for that patch points to the original line 17.

For each text file the exporter tracks which original lines the model has seen through `read` and `find`. An inserted or rewritten line is already visible in a previous edit. Excerpts cover remaining patch inputs with up to three surrounding lines on each side. Overlapping ranges merge. The builder checks the edits against their old text and verifies the final digest. Use the standard export for binary edits.

The file choices and line ranges come from looking at the edits after development. They give the model hints about where to work. Use the [standalone exercises](EVALUATION.md) to evaluate a model's ability to locate the relevant code on its own.

In this variant `manifest.json` has `context` set to `base-excerpts`. Every index entry includes `context.spans` with paths and inclusive one-based ranges. The counts `context.replaced` and `context.missing` cover nonblank lines in the old side of patches, including unchanged context within a hunk. The second count tells you how many of those lines were unseen before the supplemental excerpts were added.

## Replay

Run only recordings you trust. Replay executes Blood programs with the permissions of your account. Use a disposable environment for independent verification. Review [mise.toml](../mise.toml) before trusting the checkout.

```sh
mise trust
mise install
mise run corpus -- fetch data/*.jsonl.gz
mise run replay -- data/*.jsonl.gz
```

For a faster check on a machine with spare CPU and memory, try `mise run replay -- --jobs 2 data/*.jsonl.gz`. Replay keeps at most two tasks in flight in this example. Each has its own temporary directory. Reports appear in input order. The same `--jobs` option works with `corpus pack` and leaves the compressed output unchanged. Both commands default to one task at a time.

Fetch clones the referenced GitHub repositories into `projects/` and fetches `main` for existing clones. It leaves your checked-out branches untouched. Use `--projects PATH` on both commands to put the repositories elsewhere.

Replay reads the pinned Git objects into an empty temporary directory for each task. Every recorded observation, including a failed command, must match. Replay compares the final sources with the submitted Git tree, then runs the checker and full test suite again. Transfusion must report at least one passing test and no failures.

## Action reference

Some programs load templates, images or interface files directly from their checkout. Replay restores regular files from the starting Git commit, omitting hidden paths and the top-level `build` directory. Only the recorded manifest, Blood sources and versioned inputs participate in tool reads and edits. Other resources stay at their starting revision. A task that depends on a missing build product or an unrecorded resource change can fail replay and is excluded from publication.

| Function | Arguments | Result |
| --- | --- | --- |
| `list` | None | Sorted project file paths |
| `read` | `path`, inclusive one-based `start` and `end` | Numbered text or an error |
| `find` | Literal `query` | First 40 matching lines and total match count |
| `create` | `path`, `text` | Created path |
| `edit` | `path`, ascending `hunks` with `line`, `old` and `new` | Changed path |
| `remove` | `path`, previous content as `old` | Removed path |
| `check`, `test`, `run` | Optional `args` list | Exit status, stdout, stderr and test names for a suite |

Hunks use one-based line numbers in the pre-edit file. Apply them from the bottom up and check the old text before replacing it. Binary fixture content uses an object with a `base64` field. The initial and final digests cover a sorted compact JSON map of the recorded files encoded as UTF-8. Version 1 covers Blood source and the manifest. Version 2 also covers examples and fixtures.

## Build a batch

Review the inputs for private information before publishing. The packer checks direct Git parentage and reachability from the local `origin/main` reference. Fetch the latest branch first. The packer rejects duplicate commits or task descriptions, replays every row and refuses to overwrite an existing batch.

```sh
python3 -m lab.corpus pack --output local.jsonl.gz runs/live/blood-spruce/*.json
```

Supply one `--previous PATH` per earlier batch when checking new recordings for duplicates. Keep one task per line. A count of actions, tests, release pairs or possible future tasks would overstate the number of development sessions.
