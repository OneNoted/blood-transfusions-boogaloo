# Grade a fresh implementation

[Download the evaluation archive for the 512-task release](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/benchmark-0002/bench-512.zip). It contains **82 exercises** selected from the [512 development recordings](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/tag/traces-0002). These are the same held-out tasks in a form that lets you test a new implementation. The archive includes the initial files and the grading material, so no project clones are needed.

Run only programs you trust. Grading invokes the pinned Blood interpreter with the permissions of your account. Temporary directories keep outputs separate. Use a disposable environment for untrusted code.

## Try one case

Review the repository's mise configuration and run `mise trust` and `mise install` first. Put the downloaded ZIP in the repository root. Choose a new directory for the case. The example uses test-driven mode so the expected function names and signatures are visible.

```sh
mise run benchmark -- list bench-512.zip
mise run benchmark -- start --with-tests bench-512.zip blood-nightjar-0fe0b89b3e45 runs/stop-times
```

The second command prints the task and creates a project at its starting revision with the new tests installed. In this example, implement `service_time` and `stamp` to parse and format GTFS times to the second. Preserve the existing strict clock command. From inside the new directory, `transfusion test` runs the acceptance tests. A solution can add, remove or change implementation files under `src/`. Keep file names ending in `_tests.blood` for tests.

From the repository root, grade the result.

```sh
mise run benchmark -- grade bench-512.zip blood-nightjar-0fe0b89b3e45 runs/stop-times
```

The original program should fail this command. A correct submission exits with status zero and prints a JSON object with `passed` set to true and a test count. The grader copies implementation files into a fresh directory, restores the recorded tests, manifest and data files, and runs both `check` and `test`. It checks that all expected test names ran, including repeated names. Changes to `_tests.blood` files in the candidate directory have no effect on grading.

## Run an evaluation

| Split | Project | Exercises |
| --- | --- | ---: |
| Validation | Galley | 63 |
| Test | Nightjar | 19 |

Choose one mode for the entire evaluation. With `--with-tests`, the new tests are visible from the start. Omit the option for a task with only the original files. In the latter mode, avoid giving the model access to grader diagnostics until its answer is final. Report which mode you used.

Use the training partition of the matching SFT release. Give the model the task text and only the directory returned by `start`. Keep the ZIP, submitted Git history and all other task directories outside its environment. Start a new session for every case. Later snapshots can contain solutions to earlier cases in the same project. These are public repositories, so the benchmark cannot rule out prior exposure.

Use Galley for tuning prompts and picking checkpoints. Reserve Nightjar for the final measurement. Count one point per passing case. Report the numerator, denominator and how many attempts you allowed. The suite can accept a different implementation from the published one. Tests that call a specific public function may require matching its name and signature. Passing the suite demonstrates the tested behavior only.

## Selection and reproduction

Each candidate needs a working starting suite, separate test and implementation changes, and unchanged manifest and fixture files. The final suite must retain all original test names and add at least one. The new tests must fail against the starting code and pass against the published solution with exactly the recorded test names. Failure can occur while resolving a missing declaration or running a test.

The 82 cases add 240 tests in total. With the new tests installed, 3 starting revisions failed at `check` and 79 at `test`. All 82 published implementations passed. These counts describe the packaging checks.

To rebuild from Git, use the same two recording batches.

```sh
mise run corpus -- fetch data/batch-0001.jsonl.gz data/batch-0002.jsonl.gz
mise run benchmark -- build --validation blood-galley --test blood-nightjar --output rebuilt.zip data/batch-0001.jsonl.gz data/batch-0002.jsonl.gz
```

Inside the ZIP, `tasks.jsonl` contains prompts, split names, IDs and starting commits. `grading.jsonl` indexes the starting files and replacement tests by content hash. It also lists the expected test names, the added names and the baseline failure stage. The loader checks the SHA-256 digest of each file it reads from `blobs/`. The compiler revision and split counts are in `manifest.json`.
