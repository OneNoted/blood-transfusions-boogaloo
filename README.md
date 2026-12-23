# Blood transfusions boogaloo

Our research uses 24 standalone [Blood](https://github.com/anomalyco/blood) projects and their Git histories to answer two questions.

- [How well can coding models read, write and debug Blood in an existing project?](#evaluate-a-model)
- [How closely does Transfusion match Anomaly’s Blood compiler on the same code?](#compiler-compatibility)

## Evaluate a model

Each of the [107 benchmark exercises](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/benchmark-0005/bench-1280.zip) starts at the commit just before a change. For example, can a model add tables to Galley, a PDF typesetter? It has to parse rows, reject inconsistent column counts and size columns to fit their contents without breaking existing layouts.

You can evaluate an existing model without training it or cloning the 24 projects. To try the table exercise, [set up mise](#check-the-verifier) and download the benchmark ZIP to this repository’s root. This example shows the model the new tests because they specify function names the prompt leaves open.

```sh
mise run benchmark -- start --with-tests bench-1280.zip blood-galley-13f4283504ac runs/tables
```

Give the model only the printed task and the contents of `runs/tables`. The ZIP, Git history and [development traces](#development-traces) can reveal answers. Once the model finishes, grade its changes in an isolated environment.

```sh
mise run benchmark -- grade bench-1280.zip blood-galley-13f4283504ac runs/tables
```

The grader restores the original and new tests, then runs [Transfusion](#what-counts-as-a-pass). It rejects the unchanged project and reports `{"passed":true,"tests":16}` for the published implementation. A different solution can pass too.

For a [model comparison](data/EVALUATION.md#run-an-evaluation), use the **73 Galley exercises** to choose prompts and tool settings. Keep those settings fixed for the **34 Nightjar exercises**. Start a fresh session for each task and give each model the same [tools](data/EVALUATION.md#use-the-training-tools), call budget and access to tests.

Report how many of the 34 tasks each model solved, how many attempts it had and whether it saw the new tests. These projects are public, so prior exposure is possible.

## Compiler compatibility

We developed the projects with [Transfusion](https://github.com/AfkaraLP/transfusion), an independent implementation of Blood, while Anomaly’s compiler was still private. Then we ran both on the same code.

| | Transfusion | Blood 0.0.20 |
|---|---|---|
| Tagged versions that build unchanged | 364 of 364 | **0 of 364** |
| Definitions accepted after mechanical renames, in the latest version of 23 projects | all | about **86%** |

Every version trips over syntax that Blood dropped before its release, such as `copy struct`. After renaming only what a script can rename, about 2,500 of 17,800 definitions are still refused. Optic comes closest with 97%, Daybook is furthest away with 68%. Most of the rest are methods that Blood never had or names differently, effects that Transfusion did not ask for, and values that were moved or borrowed where Blood wants it written down. Lantern is not counted, since its tests used byte escapes that need a person to translate.

The [Transfusion baseline](data/releases-0001.jsonl) has 52,699 passing test runs, where a test that appears in several versions counts once per version. The [Blood report](data/official-0001.jsonl) lists what the compiler refused in each version. To repeat it with the Blood you have installed:

```sh
python3 -m lab.compatibility blood-projects-0001.zip --jobs 4 > official.jsonl
```

## Get all 24 projects

[Download the Git histories](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/projects-0001/blood-projects-0001.zip) or [search the source offline](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/projects-0001/library.html). The 11.7 MB ZIP contains 2,583 commits and 364 version tags. Every project is a separate repository. The 24 restored heads passed 5,522 native tests on the pinned version of Transfusion. [Every version tag](data/HISTORIES.md#check-every-tagged-version) also passed its own suite.

From this checkout, [verify the download](data/HISTORIES.md) and restore to a new directory.

```sh
python3 -m lab.histories restore blood-projects-0001.zip projects-restored
git -C projects-restored/blood-firefly log --oneline -5
```

For tasks that span releases, the [327 release pairs](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/projects-0001/release-pairs.jsonl) identify both commits, the release notes and the size of each change. These pairs came from [ReleaseSynth](https://github.com/DonaldLamNL/ReleaseSynth) with local support for Blood files and manifests. They are inputs for generating new tasks. The recordings below come from work on individual commits.

## Development traces

The **1,874 development recordings** capture how changes were made across all 24 projects. In 1,021 recordings a command fails before the final test suite passes. Replaying a recording verifies the original work. Measuring a model’s performance requires a fresh attempt.

The archives use the split names `train` (1,730 recordings from 22 projects), `validation` (78 from Galley) and `test` (66 from Nightjar). The [107 benchmark exercises](#evaluate-a-model) come from the validation and test splits. For each exercise, the starting code fails the new checks and the published implementation passes them.

We provide three exports in supervised fine-tuning (SFT) format. All three contain the same tasks and splits. We haven’t trained a model on these recordings.

- [Compact test reports with starting code](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/traces-0008/blood-sft-1874-compact.zip) replace long lists of passing tests with a count. All failures and diagnostics stay intact.
- [Full test reports with starting code](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/traces-0008/blood-sft-1874-context.zip) include the same code excerpts and the names of all tests. Both exports [select excerpts using the later edits](data/README.md#supply-the-old-code-with-a-task), which gives the model hints about which files to open.
- [Full test reports with the task alone](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/traces-0008/blood-sft-1874.zip) preserve the original prompt without file hints. Use this version to study file selection.

[Prepare token IDs and assistant-only labels](data/TOKENS.md) with a local tokenizer, or use the [Qwen2.5-Coder-7B-Instruct copy](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/traces-0008/blood-qwen25-coder-1874.zip). The latter uses the compact archive and a 32,768-token limit. 1,727 of the 1,730 training rows fit. Longer rows remain intact in `overflow/train.jsonl`. The guide explains how to preserve the label mask and separate long conversations.

Every example contains a conversation and nine function definitions. A separate index links back to Git. Each [original recording](data/README.md) includes the requirement, starting commit, observed tool results, edits and tested commit. Use those files for replay or to [choose your own held-out projects](data/README.md#hold-out-entire-projects).

```sh
python3 -m lab.corpus stats data/*.jsonl.gz
python3 -m lab.corpus chat data/*.jsonl.gz > training.jsonl
```

The second command combines all projects. Keep that export separate from the training split if you want to measure performance on the reserved projects.

## Try a project

Download an HTML file and open it locally. Each demo works offline.

- [Hearth](https://github.com/OneNoted/blood-hearth/releases/download/v0.9.0/chimes.html) shows a Blood program running inside a WebAssembly interpreter written in Blood. Choose the first bell in the call tree, select Caller and press the right arrow. Follow the jump from byte 1105 to 453.
- [Fulcrum](https://github.com/OneNoted/blood-fulcrum/releases/download/v0.9.0/fulcrum.html) lets you build machines and hear them move. Open Sound, choose Carillon and enable the speaker at low volume. Move one of the beams, rewind and save the performance as a WAV.
- [Relay](https://github.com/OneNoted/blood-etch/releases/download/v0.23.0/relay.html) simulates a keypad. Press 7, 4 and 5, reverse the diode at 4 and follow the current that makes key 8 appear pressed.
- [Gannet Reach](https://github.com/OneNoted/blood-ridgeline/releases/download/v0.23.0/expedition.html) follows an expedition across a fictional island. Choose a checkpoint on the 3D terrain and inspect the climb on the route profile.
- [The Reading Room](https://github.com/OneNoted/blood-daybook/releases/download/v0.15.0/reading-room.html) schedules 56 events across a clock change. Compare the elapsed time with the wall clock on March 29.
- [Apogee](https://github.com/OneNoted/blood-apogee/releases/download/v0.7.0/apogee.html) puts you in the cockpit of a mountain courier. Pick First ferry in a WebGL 2 browser. Turn on the speaker for two taps when it’s time to brake. Choose Fly along, then Race this log after landing. The blue courier follows the exact flight you watched. Take a shorter line into the first ring and check the split timer.
- [Farad](https://github.com/OneNoted/blood-farad/releases/download/v0.12.0/farad.html) opens 16 circuit studies. In the stocked filter, open Limits to find the tightest constraint. Move the cursors over a voltage peak, compare the curves and export the measurements as CSV or the plot as SVG.
- [Cartograph](https://github.com/OneNoted/blood-cartograph/releases/download/v0.7.0/cartograph.html) puts you in charge of a trading ship in the Wick Isles. Try the guided first voyage on chart 17 and turn on the harbor bells.
- [Bracken Bay](https://github.com/OneNoted/blood-nightjar/releases/download/v0.12.0/bracken.html) lets you compare journeys during a signal fault, lift outage or high winds. Open Compare holds, choose Delays and change the Island shift delay from 30 to 31 seconds to see who misses the ferry.
- [Thistle](https://github.com/OneNoted/blood-rivet/releases/download/v0.13.0/Thistle.html) turns a crank into a 36 mm linear stroke. The [drawing set](https://github.com/OneNoted/blood-rivet/releases/tag/v0.13.0) includes a section, a pressure angle plot and the assembly in STEP format.
- [Meridian](https://github.com/OneNoted/blood-rivet/releases/download/v0.9.0/Meridian.html) is a twelve-hour clock. Take apart the 23 pieces and follow the two pairs of gears that drive the hands.
- [Rivet gearbox](https://github.com/OneNoted/blood-rivet/releases/download/v0.8.0/reducer.html) lets you run a geared mechanism and inspect it in section. In the [arm study](https://github.com/OneNoted/blood-rivet/releases/download/v0.8.0/arm-review.html), click a red point on the pen trail to see two axles collide.
- [Optic Darkroom](https://github.com/OneNoted/blood-optic/releases/download/v0.7.0/studio.html) lets you grade photos and export PNGs.
- [Soundloom Studio](https://github.com/OneNoted/blood-soundloom/releases/download/v0.13.0/session.html) opens a tracker with a sampler and MIDI export.
- [Herbarium](https://github.com/OneNoted/blood-groove/releases/download/v0.24.0/herbarium-review.html) plays three short movements for two reeds. Select Foxglove, loop a three-second passage on the loudness chart and switch between the original and a −16 LUFS preview.
- [Cairn](https://github.com/OneNoted/blood-groove/releases/download/v0.27.0/cairn.html) compares six guitar strings against a reference pitch. Listen to the beats in the first low E and check its tuning. [Turning Glass](https://github.com/OneNoted/blood-groove/releases/download/v0.26.0/turning-studio.html) lets you edit the sequence and reverse individual clips.
- [Citrus FM](https://github.com/OneNoted/blood-groove/releases/download/v0.9.0/citrus.html) plays a 16-second instrumental. Select a loop and zoom in to the individual samples or step between FLAC frames.
- [Night Ferry](https://github.com/OneNoted/blood-soundloom/releases/download/v0.16.0/arranger.html) opens a six-track arrangement. Listen to the [original mix](https://github.com/OneNoted/blood-soundloom/releases/download/v0.15.0/night-ferry.wav), then change the fades or solo a part.
- [Glass House](https://github.com/OneNoted/blood-soundloom/releases/download/v0.22.0/player.html) follows an original duet on the page. Slow down a passage, mute a voice or loop it with a metronome. Download the [printable scores](https://github.com/OneNoted/blood-soundloom/releases/tag/v0.21.0) to play along.

Search the [Blood source library](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/projects-0001/library.html) across 3,695 files from 24 projects. Try `def:main` to see the entry points or `def:operand` to compare the query parser with a WebAssembly stack reader. Click a line number to see why it matched. The [file list](https://github.com/OneNoted/blood-transfusions-boogaloo/releases/download/projects-0001/sources.json) gives the Git revision and digest for each source.

Search [Blood bookshelf](https://github.com/OneNoted/blood-lantern/releases/download/v0.7.0/bookshelf.html) for `firmware OR "reverse debugger"` to find examples across 215 READMEs and release notes from 17 projects. Lantern shows the original line and explains how it ranked the result.

To see how a project evolved, open Lode’s [Firefly history](https://github.com/OneNoted/blood-lode/releases/download/v0.7.0/Firefly.html) or [Spruce history](https://github.com/OneNoted/blood-lode/releases/download/v0.7.0/Spruce.html). Each has 98 commits. The larger [Soundloom](https://github.com/OneNoted/blood-lode/releases/download/v0.12.0/Soundloom.html) and [Kestrel](https://github.com/OneNoted/blood-lode/releases/download/v0.12.0/Kestrel.html) histories cover 261 and 143 commits respectively. Pick a tag to read its source and compare it with the previous release. Some lines are masked in these previews.

For a look inside a disk, open [Atoll’s sector map](https://github.com/OneNoted/blood-atoll/releases/download/v0.12.0/buoy.html). Find `START.TXT` at sector 64 and inspect the station number at byte 32,775.

For an embedded project, boot [two 2 KiB disks](https://github.com/OneNoted/blood-firefly/releases/tag/v0.12.0) on Firefly to sample a signal or run a glider. A third disk runs a [two-axis plotter](https://github.com/OneNoted/blood-firefly/releases/tag/v0.17.0) that draws a sailboat. The [Kestrel controller](https://github.com/OneNoted/blood-kestrel/releases/tag/v0.18.0) includes an ELF file, a debugger session and two waveforms for the simulated RISC-V board.

For a print project, Galley typeset [The Last Crossing](https://github.com/OneNoted/blood-galley/releases/download/v0.5.0/the-last-crossing.pdf) from [this manuscript](https://github.com/OneNoted/blood-galley/blob/v0.5.0/examples/keeper.gal). [The Small Archive](https://github.com/OneNoted/blood-galley/releases/tag/v0.13.0) includes an interactive workbook and a version for duplex printing.

## Projects

| Project | What you can do |
| --- | --- |
| [Apogee](https://github.com/OneNoted/blood-apogee) | Fly a twin-rotor courier around six mountain stations and plan a route with the flight director |
| [Atoll](https://github.com/OneNoted/blood-atoll) | Repack FAT12, FAT16 and FAT32 volumes, compare files across formats and recover orphaned clusters |
| [Cartograph](https://github.com/OneNoted/blood-cartograph) | Sail the Wick Isles, trade cargo and plan a voyage around shifting tides |
| [Daybook](https://github.com/OneNoted/blood-daybook) | [Schedule a handover](https://github.com/OneNoted/blood-daybook/releases/download/v0.15.0/daybook.html) across two clock changes, set a quorum and save a calendar hold |
| [Etch](https://github.com/OneNoted/blood-etch) | [Move components](https://github.com/OneNoted/blood-etch/releases/download/v0.18.0/studio.html) on the Beacon indicator board, check clearances and [open the KiCad project](https://github.com/OneNoted/blood-etch/releases/tag/v0.15.0) |
| [Farad](https://github.com/OneNoted/blood-farad) | Plot filter response, simulate switching transients and compare measurements with ngspice |
| [Firefly](https://github.com/OneNoted/blood-firefly) | Compile Wick programs, boot a preemptive kernel on a simulated 16-bit CPU and inspect device waveforms |
| [Folio](https://github.com/OneNoted/blood-folio) | Edit a budget in the browser, recalculate dependent formulas and exchange workbooks with LibreOffice |
| [Fulcrum](https://github.com/OneNoted/blood-fulcrum) | [Play a bank shot](https://github.com/OneNoted/blood-fulcrum/releases/download/v0.9.0/fulcrum.html), replay three impacts in one tick or build a machine to fill a work order |
| [Galley](https://github.com/OneNoted/blood-galley) | Typeset books with footnotes, subset TrueType fonts and impose folded print sheets |
| [Groove](https://github.com/OneNoted/blood-groove) | [Edit FLAC down to one sample](https://github.com/OneNoted/blood-groove/releases/tag/v0.7.0) or [compare the two voices of Foxglove](https://github.com/OneNoted/blood-groove/releases/download/v0.13.0/foxglove.html) by ear and pitch |
| [Hearth](https://github.com/OneNoted/blood-hearth) | [Replay sensor firmware](https://github.com/OneNoted/blood-hearth/blob/v0.7.0/docs/releases/v0.7.0.md) against recorded device data and [compare two Transfusion builds](https://github.com/OneNoted/blood-hearth/blob/v0.4.0/docs/releases/v0.4.0.md) against Node |
| [Kestrel](https://github.com/OneNoted/blood-kestrel) | Link C and RISC-V assembly, boot from flash and debug firmware on a simulated RV32IMC machine |
| [Lantern](https://github.com/OneNoted/blood-lantern) | Search a local collection for phrases, filter by path or line and inspect how each match was ranked |
| [Lode](https://github.com/OneNoted/blood-lode) | Read packed Git history, compare releases offline and trace individual lines across file renames |
| [Nightjar](https://github.com/OneNoted/blood-nightjar) | Plan step-free journeys on GTFS timetables with overnight services and arrival deadlines |
| [Optic](https://github.com/OneNoted/blood-optic) | Render vector scenes, composite in linear light and encode still or animated PNGs |
| [Quarry](https://github.com/OneNoted/blood-quarry) | Import CSV into a persistent SQL database, inspect query plans and run window functions |
| [Ridgeline](https://github.com/OneNoted/blood-ridgeline) | [Find the last dry crossing](https://github.com/OneNoted/blood-ridgeline/releases/download/v0.23.0/gannet.html) on Gannet Reach. Raise the water from 112.8 m to 112.9 m to cut the route |
| [Rivet](https://github.com/OneNoted/blood-rivet) | Design a mechanism, check clearances in a [section drawing](https://github.com/OneNoted/blood-rivet/releases/tag/v0.6.0) and export a [STEP assembly](https://github.com/OneNoted/blood-rivet/releases/tag/v0.12.0) |
| [Shuttle](https://github.com/OneNoted/blood-shuttle) | Generate a standalone Blood parser, then [step through a parse](https://github.com/OneNoted/blood-shuttle/releases/download/v0.16.0/shuttle.html) and repair a missing parenthesis |
| [Soundloom](https://github.com/OneNoted/blood-soundloom) | Write a score, [rehearse a waltz](https://github.com/OneNoted/blood-soundloom/releases/download/v0.28.0/play.html), arrange stems and export WAV and MIDI |
| [Spruce](https://github.com/OneNoted/blood-spruce) | Compile scripts, [rewind a payment in Neovim](https://github.com/OneNoted/blood-spruce/blob/v0.10.0/docs/releases/v0.10.0.md) and refactor through a [language server](https://github.com/OneNoted/blood-spruce/blob/v0.8.0/docs/releases/v0.8.0.md) |
| [Strata](https://github.com/OneNoted/blood-strata) | Record telemetry on simulated SPI NOR flash and recover a filesystem after power loss |

Clone any project and review its `mise.toml`. From its root, run `mise trust`, `mise install` and `mise run test`. The [Quarry releases](https://github.com/OneNoted/blood-quarry/tags), for example, let you check out a working database before and after the planner landed. Look in `docs/releases/` for examples and compatibility notes.

For a pipeline that connects two projects, check out Quarry and Spruce in sibling directories. From Spruce, run the following command after installing both packages.

```sh
(cd ../blood-quarry && mise run run -- --json 'select id,region,units from orders order by id' examples/orders.csv) | mise run run -- filter examples/dispatch.spr -
```

Quarry reads four CSV rows. The [Spruce script](https://github.com/OneNoted/blood-spruce/blob/v0.5.0/examples/dispatch.spr) counts 33 shipped units across three regions and keeps order 3 pending because its quantity is missing.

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
