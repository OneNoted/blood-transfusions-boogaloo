# Blood transfusions boogaloo

A collection of standalone [Blood](https://github.com/anomalyco/blood) projects and replayable coding tasks for supervised fine-tuning. Each project keeps its own Git history. This repository holds the verifier and the data tools.

## Development traces

The [first batch](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/tag/traces-0001) contains 256 replayed changes across eight repositories. In 102 of them you can see a command fail before the final test suite passes. Each record links one requirement to a parent commit, observed tool calls, source patches and a tested commit.

```sh
python3 -m lab.corpus stats data/*.jsonl.gz
python3 -m lab.corpus chat data/*.jsonl.gz > training.jsonl
```

For a ready-to-train split with full projects reserved for validation and testing, [build a dataset](data/README.md#hold-out-entire-projects) with a single command. Each training line includes the available tool definitions. You can trace every example back to a Git commit through the archive index.

## Try a project

Download [Cartograph](https://github.com/OneNoted/blood-cartograph/releases/download/v0.4.0/cartograph.html), [Optic Darkroom](https://github.com/OneNoted/blood-optic/releases/download/v0.7.0/studio.html) or [Soundloom Studio](https://github.com/OneNoted/blood-soundloom/releases/download/v0.13.0/session.html) and open the HTML file in a browser. Each contains a working WebAssembly build and runs offline. For a print example, Galley typeset [The Last Crossing](https://github.com/OneNoted/blood-galley/releases/download/v0.5.0/the-last-crossing.pdf) from [this manuscript](https://github.com/OneNoted/blood-galley/blob/v0.5.0/examples/keeper.gal).

## Projects

| Project | What you can do |
| --- | --- |
| [Cartograph](https://github.com/OneNoted/blood-cartograph) | Sail the Wick Isles, trade cargo and plan a voyage around shifting tides |
| [Firefly](https://github.com/OneNoted/blood-firefly) | Assemble guest programs, boot a preemptive kernel on a simulated 16-bit CPU and inspect device waveforms |
| [Galley](https://github.com/OneNoted/blood-galley) | Typeset books with footnotes, subset TrueType fonts and impose folded print sheets |
| [Kestrel](https://github.com/OneNoted/blood-kestrel) | Assemble RV32IM instructions into machine code and compare the bytes with Clang |
| [Nightjar](https://github.com/OneNoted/blood-nightjar) | Plan step-free journeys on GTFS timetables with overnight services and arrival deadlines |
| [Optic](https://github.com/OneNoted/blood-optic) | Render vector scenes, composite in linear light and encode still or animated PNGs |
| [Quarry](https://github.com/OneNoted/blood-quarry) | Import CSV into a persistent SQL database, inspect query plans and run window functions |
| [Soundloom](https://github.com/OneNoted/blood-soundloom) | Edit a sampled instrument, arrange songs and crossfades, then export WAV and MIDI |
| [Spruce](https://github.com/OneNoted/blood-spruce) | Compile scripts to bytecode, capture variables in closures and profile recursive calls |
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
