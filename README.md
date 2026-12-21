# Blood transfusions boogaloo

A collection of standalone [Blood](https://github.com/anomalyco/blood) projects and replayable coding tasks for supervised fine-tuning. Each project keeps its own Git history. This repository holds the verifier and the data tools.

## Projects

| Project | What you can do |
| --- | --- |
| [Firefly](https://github.com/OneNoted/blood-firefly) | Assemble a program and step through a 16-bit computer with a cycle budget |
| [Nightjar](https://github.com/OneNoted/blood-nightjar) | Resolve service times that run past midnight and cross calendar years |
| [Quarry](https://github.com/OneNoted/blood-quarry) | Import CSV into a persistent SQL database, inspect query plans and run window functions |
| [Soundloom](https://github.com/OneNoted/blood-soundloom) | Sequence music in an offline WebAssembly studio and export WAV and MIDI |
| [Spruce](https://github.com/OneNoted/blood-spruce) | Compile expressions to bytecode and run them on a checked stack machine |
| [Strata](https://github.com/OneNoted/blood-strata) | Record telemetry on simulated NOR flash and recover a filesystem after power loss |

Clone any project and run `mise install` and `mise run test` from its root. The [Quarry releases](https://github.com/OneNoted/blood-quarry/tags), for example, let you check out a working database before and after the planner landed. Look in `docs/releases/` for examples and compatibility notes.

[Record and replay a development task](RECORDING.md) to capture a change against a specific Git revision.

## Check the verifier

Install [mise](https://mise.jdx.dev/) and Git on Linux. Mise builds Transfusion once and shares that revision across projects.

```sh
mise install
mise run test
```

The example passenger arrives at 01:01. Trains run every ten minutes. The test first checks that the verifier rejects a trip leaving at 01:00, then checks that the repaired program returns 01:10.

```sh
mise run demo
```

The expected output is `Next train at minute 70`.

## What counts as a pass

The build pins [Transfusion](https://github.com/AfkaraLP/transfusion/tree/543fb88ec255ab785ac9098b5693c81f5394a580). Its checker can accept programs with type errors. A test filter can also match zero tests and exit successfully. Run the program and require a nonempty passing suite. Results describe this revision of Transfusion. Compatibility with Anomaly's compiler remains unverified.
