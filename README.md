# Blood transfusions boogaloo

A collection of standalone [Blood](https://github.com/anomalyco/blood) projects and replayable coding tasks for supervised fine-tuning. Each project keeps its own Git history. This repository holds the verifier and the data tools.

## Development traces

[Download the training archive](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/traces-0002/blood-sft-512.zip) for **512 replayed coding tasks** across ten repositories. The archive has 408 training examples, 68 Galley examples for validation and 36 Nightjar examples for testing. Each line contains a conversation and function definitions. A separate index links back to Git.

In 246 tasks a command fails before the final test suite passes. Each [original recording](data/README.md) includes the requirement, starting commit, observed tool results, edits and tested commit. Use those files for replay or to [choose your own held-out projects](data/README.md#hold-out-entire-projects).

```sh
python3 -m lab.corpus stats data/*.jsonl.gz
python3 -m lab.corpus chat data/*.jsonl.gz > training.jsonl
```

The second command combines all projects. Keep that export separate from the training split if you want to measure performance on the reserved projects.

## Try a project

Download [Cartograph](https://github.com/OneNoted/blood-cartograph/releases/download/v0.4.0/cartograph.html), [Optic Darkroom](https://github.com/OneNoted/blood-optic/releases/download/v0.7.0/studio.html) or [Soundloom Studio](https://github.com/OneNoted/blood-soundloom/releases/download/v0.13.0/session.html) and open the HTML file in a browser. Each contains a working WebAssembly build and runs offline. For a print example, Galley typeset [The Last Crossing](https://github.com/OneNoted/blood-galley/releases/download/v0.5.0/the-last-crossing.pdf) from [this manuscript](https://github.com/OneNoted/blood-galley/blob/v0.5.0/examples/keeper.gal).

You can also listen to [Night Ferry](https://github.com/OneNoted/blood-soundloom/releases/download/v0.15.0/night-ferry.wav), a six-track arrangement rendered by Soundloom, or print [The Dawn Count](https://github.com/OneNoted/blood-galley/releases/tag/v0.11.0), a bird survey workbook with two reusable field cards.

## Projects

| Project | What you can do |
| --- | --- |
| [Cartograph](https://github.com/OneNoted/blood-cartograph) | Sail the Wick Isles, trade cargo and plan a voyage around shifting tides |
| [Firefly](https://github.com/OneNoted/blood-firefly) | Compile Wick programs, boot a preemptive kernel on a simulated 16-bit CPU and inspect device waveforms |
| [Galley](https://github.com/OneNoted/blood-galley) | Typeset books with footnotes, subset TrueType fonts and impose folded print sheets |
| [Kestrel](https://github.com/OneNoted/blood-kestrel) | Assemble and link RISC-V objects with C, then run them on a simulated RV32IM machine |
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
