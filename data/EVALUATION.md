# Grade a fresh implementation

[Download the evaluation archive for the 1,280-task release](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/benchmark-0005/bench-1280.zip). It contains **107 exercises** selected from the [1,280 development recordings](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/tag/traces-0005). These are the same held-out tasks in a form that lets you test a new implementation. The archive includes the initial files and the grading material, so no project clones are needed.

Run only programs you trust. Grading invokes the pinned Transfusion interpreter with the permissions of your account. Temporary directories keep outputs separate. Use a disposable environment for untrusted code.

## Try one case

Review the repository's mise configuration and run `mise trust` and `mise install` first. Put the downloaded ZIP in the repository root. Choose a new directory for the case. The example uses test-driven mode so the expected function names and signatures are visible.

```sh
mise run benchmark -- list bench-1280.zip
mise run benchmark -- start --with-tests bench-1280.zip blood-nightjar-0fe0b89b3e45 runs/stop-times
```

The second command prints the task and creates a project at its starting revision with the new tests installed. In this example, implement `service_time` and `stamp` to parse and format GTFS times to the second. Preserve the existing strict clock command. From inside the new directory, `transfusion test` runs the acceptance tests. A solution can add, remove or change implementation files under `src/`. Keep file names ending in `_tests.blood` for tests.

From the repository root, grade the result.

```sh
mise run benchmark -- grade bench-1280.zip blood-nightjar-0fe0b89b3e45 runs/stop-times
```

The original program should fail this command. A correct submission exits with status zero and prints a JSON object with `passed` set to true and a test count. The grader copies implementation files into a fresh directory, restores the recorded tests, manifest and data files, and runs both `check` and `test`. It checks that all expected test names ran, including repeated names. Changes to `_tests.blood` files in the candidate directory have no effect on grading.

## Use the training tools

The session driver starts one case and accepts assistant messages over standard input. It runs the same nine functions that appear in the training archive. It makes no model requests. Run it in an isolated environment if you are evaluating model output. In particular, `run`, `test` and the final grade can execute submitted code.

```sh
mise run session -- bench-1280.zip blood-nightjar-0fe0b89b3e45 runs/interactive --with-tests
```

For a model trained with [short test reports](README.md#shorten-successful-test-reports), add `--compact-tests` to the session command. The grade still uses the full test suite.

The first line on standard output contains `messages` and `tools`. Send those two fields to your inference client. For a manual trial, enter one line at a time.

```jsonl
{"role":"assistant","tool_calls":[{"id":"c1","type":"function","function":{"name":"list","arguments":"{}"}}]}
{"role":"assistant","tool_calls":[{"id":"c2","type":"function","function":{"name":"test","arguments":"{}"}}]}
{"role":"assistant","content":"I left the original implementation unchanged."}
```

The first two replies contain tool messages. Append each assistant message and the returned `messages` to the conversation. Function arguments and tool results are JSON strings, exactly as they are in the training archive. Several calls in one message run in order. A bad call envelope returns an `error` before any call in the message runs. Incorrect function arguments and edits that fail to match return a tool observation so the model can try again.

A final answer ends the attempt. The last line has `calls` and `grade`. The example above should produce `grade.passed` equal to false. Check that field to score an attempt. A process that reaches a grade exits successfully even when the answer fails. Closing the pipe before an answer produces no grade. Use a fresh directory to try again.

The default limit is 128 tool calls. Use `--max-calls` to set the budget for your evaluation. A request over budget leaves the files untouched. The driver includes examples and fixtures in searches, as in version 2 recordings. To reproduce an older recording's exact file view, use the [replay command](README.md#replay).

## Run an evaluation

| Split | Project | Exercises |
| --- | --- | ---: |
| Validation | Galley | 73 |
| Test | Nightjar | 34 |

Choose one mode for the entire evaluation. With `--with-tests`, the new tests are visible from the start. Omit the option for a task with only the original files. In the latter mode, avoid giving the model access to grader diagnostics until its answer is final. Report which mode you used.

Use the training partition of the matching SFT release. Give the model the task text and only the directory returned by `start`. Keep the ZIP, submitted Git history and all other task directories outside its environment. Start a new session for every case. Later snapshots can contain solutions to earlier cases in the same project. These are public repositories, so the benchmark cannot rule out prior exposure.

Use Galley for tuning prompts and picking checkpoints. Reserve Nightjar for the final measurement. Count one point per passing case. Report the numerator, denominator and how many attempts you allowed. The suite can accept a different implementation from the published one. Tests that call a specific public function may require matching its name and signature. Passing the suite demonstrates the tested behavior only.

## Selection and reproduction

Each candidate needs a working starting suite, separate test and implementation changes, and unchanged manifest and fixture files. The final suite must retain all original test names and add at least one. The new tests must fail against the starting code and pass against the published solution with exactly the recorded test names. Failure can occur while resolving a missing declaration or running a test.

The 107 cases add 320 tests in total. With the new tests installed, 4 starting revisions failed at `check` and 103 at `test`. All 107 published implementations passed. These are checks on the exercise set. A model score requires fresh attempts.

To rebuild from Git, use the first five recording batches.

```sh
mise run corpus -- fetch data/batch-000[1-5].jsonl.gz
mise run benchmark -- build --validation blood-galley --test blood-nightjar --output rebuilt.zip data/batch-000[1-5].jsonl.gz
```

Inside the ZIP, `tasks.jsonl` contains prompts, split names, IDs and starting commits. `grading.jsonl` indexes the starting files and replacement tests by content hash. It also lists the expected test names, the added names and the baseline failure stage. The loader checks the SHA-256 digest of each file it reads from `blobs/`. The compiler revision and split counts are in `manifest.json`.
