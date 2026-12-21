# Blood transfusions boogaloo

A collection of standalone [Blood](https://github.com/anomalyco/blood) projects and replayable coding tasks for supervised fine-tuning. Each project keeps its own Git history. This repository holds the verifier and the data tools.

## Development traces

The [first batch](data/batch-0001.jsonl.gz) contains 256 replayed changes across eight repositories. In 102 of them you can see a command fail before the final test suite passes. Each record links one requirement to a parent commit, observed tool calls, source patches and a tested commit.

```sh
python3 -m lab.corpus stats data/*.jsonl.gz
python3 -m lab.corpus chat data/*.jsonl.gz > training.jsonl
```

## Projects

| Project | What you can do |
| --- | --- |
| [Cartograph](https://github.com/OneNoted/blood-cartograph) | Sail the Wick Isles, trade cargo and plan a voyage around shifting tides |
| [Firefly](https://github.com/OneNoted/blood-firefly) | Assemble guest programs, boot a preemptive kernel on a simulated 16-bit CPU and inspect device waveforms |
| [Galley](https://github.com/OneNoted/blood-galley) | Typeset multipage PDF reports and subset a TrueType font |
| [Nightjar](https://github.com/OneNoted/blood-nightjar) | Plan step-free journeys on GTFS timetables with overnight services and arrival deadlines |
| [Optic](https://github.com/OneNoted/blood-optic) | Produce PNG images from a raster surface |
| [Quarry](https://github.com/OneNoted/blood-quarry) | Import CSV into a persistent SQL database, inspect query plans and run window functions |
| [Soundloom](https://github.com/OneNoted/blood-soundloom) | Sequence music in the [offline WebAssembly studio](https://github.com/OneNoted/blood-soundloom/releases/download/v0.7.0/session.html) and export WAV and MIDI |
| [Spruce](https://github.com/OneNoted/blood-spruce) | Compile scripts with lexical scopes and loops to bytecode, disassemble them and run them on a stack machine |
| [Strata](https://github.com/OneNoted/blood-strata) | Record telemetry on simulated SPI NOR flash and recover a filesystem after power loss |

Clone any project and review its `mise.toml`. From its root, run `mise trust`, `mise install` and `mise run test`. The [Quarry releases](https://github.com/OneNoted/blood-quarry/tags), for example, let you check out a working database before and after the planner landed. Look in `docs/releases/` for examples and compatibility notes.

[Download the recordings and export chat JSONL](data/README.md) or [record a development task](RECORDING.md) against a specific Git revision.

## Check the verifier

Install [mise](https://mise.jdx.dev/) and Git on Linux. Review [mise.toml](mise.toml) before trusting the checkout. Mise builds Transfusion once and shares that revision across projects.

```sh
mise trust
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
