# Blood transfusions boogaloo

A collection of standalone [Blood](https://github.com/anomalyco/blood) projects and replayable coding tasks for supervised fine-tuning. Each project keeps its own Git history. This repository holds the verifier and the data tools.

## Check the verifier

Bring Git, a Rust toolchain with the 2024 edition and Python 3.11 or later. Run these commands on Linux.

```sh
sh tools/bootstrap.sh
python3 -m unittest discover -s tests
```

The example passenger arrives at 01:01. Trains run every ten minutes. The test first checks that the verifier rejects a trip leaving at 01:00, then checks that the repaired program returns 01:10.

```sh
cd tests/departures
../../.tools/blood run
```

The expected output is `Next train at minute 70`.

## What counts as a pass

The build pins [Transfusion](https://github.com/AfkaraLP/transfusion/tree/543fb88ec255ab785ac9098b5693c81f5394a580). Its checker can accept programs with type errors. A test filter can also match zero tests and exit successfully. Run the program and require a nonempty passing suite. Results describe this revision of Transfusion. Compatibility with Anomaly's compiler remains unverified.
