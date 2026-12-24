# Record a development task

Review [mise.toml](mise.toml), then run `mise trust` and `mise install` in this repository. Clone the Blood project under `projects/` and start on a clean commit. The recorder runs Transfusion, which cannot read the projects as they are today, so check out a version from before their move to Anomaly’s compiler, such as `v0.12.0` of Nightjar. Keep its Blood sources in `src/` and use one `package.blood` manifest.

The recorder observes only the commands you run through it and changes to your Blood sources, examples and fixtures between commands. It records source edits as line-based patches with the old text. Shell history, editor actions and private conversations are outside the format.

## Capture a change

Start in the project directory. Give the recorder the requirement before editing.

```sh
cd projects/blood-nightjar
python3 ../../tools/record.py start 'Show minutes until the last train for each station.'
python3 ../../tools/record.py find 'fn minutes('
python3 ../../tools/record.py read src/clock.blood 1 36
```

Use `read` on the lines you plan to change, including a few lines on either side. Read the tail of a file before appending a test. This gives the model the original source needed to make the patch. A `find` response only shows the first 40 matches.

Add a failing test in Blood. Capture the failure.

```sh
python3 ../../tools/record.py test
```

Implement the change. Record the checks and run a representative input. The recorder forwards arguments after `run` to Transfusion.

```sh
python3 ../../tools/record.py check
python3 ../../tools/record.py test
python3 ../../tools/record.py run -- --help
```

Review your changes and commit one complete task. Finish with a short, factual summary.

```sh
python3 ../../tools/record.py finish 'Each station now shows the wait until its final departure.'
```

The recorder checks the parent commit, reruns the full suite and saves a JSON document under `runs/live/PROJECT/COMMIT.json` in this repository. Check the task and outputs for private data before sharing.

## Reproduce the result

Return to the root of this repository. Use a full clone of each project so Git can read the original commits. Replay only trusted inputs. Blood tests and command line programs execute with your account's permissions.

```sh
mise run replay -- runs/live/*/*.json
```

Each task gets an empty temporary directory with the base sources, example files, fixtures and an empty `build/` directory. Version 2 records changes under `examples/` and `fixtures/` at the step where they occur. Binary inputs use base64. Version 1 overlays those directories from the final commit at the start of replay. A run that reads from `build/` must produce that input during the same recording. The runner compares each observation, the final Blood source digest and the committed source tree. It runs the whole suite once more and rejects zero tests. Output paths under the project root and per-test durations are normalized. The original workspace stays untouched.
