<h1 align="center">ArticTwin</h1>

<p align="center">
  <i>Can autonomous lorries be taught to share a roundabout considerately?</i>
</p>

<p align="center">
  <a href="https://github.com/auspicie/artictwin/actions/workflows/ci.yml"><img src="https://github.com/auspicie/artictwin/actions/workflows/ci.yml/badge.svg?branch=dev" alt="CI status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-blue.svg" alt="MIT licence"></a>
  <img src="https://img.shields.io/badge/python-3.13-blue.svg" alt="Python 3.13">
  <img src="https://img.shields.io/badge/status-work%20in%20progress-orange.svg" alt="Work in progress">
</p>

<p align="center">
  <img src="docs/figures/site_layouts.png" width="85%" alt="Real vehicle paths at the two roundabouts used in this project">
</p>
<p align="center">
  <sub>Real vehicle paths at the two roundabouts used in this project, measured by drone.</sub>
</p>

## Introduction

ArticTwin is a research project about articulated lorries at roundabouts. It asks one question:

> Does making autonomous lorries more considerate of other drivers improve safety at a roundabout, and what does it cost in delay?

To answer it, the project will:

1. measure how real drivers behave at roundabouts, using drone recordings
2. build a traffic simulation in [SUMO](https://eclipse.dev/sumo/) that behaves like the real traffic
3. add a model of how a lorry and its trailer move
4. train several lorries together with reinforcement learning, varying how much each one values other drivers' outcomes

**What works today:** steps 1, 2, 3 and 6. The project measures real driver behaviour, simulates it in SUMO with tuned drivers, provides a planar tractor-semitrailer model and offers a replay-only dashboard. Reinforcement-learning proof of life is also available, but the policy is not production-ready.

<details>
<summary>Contents</summary>

- [Roadmap](#roadmap)
- [Results so far](#results-so-far)
- [Getting started](#getting-started)
- [Usage](#usage)
- [How it works](#how-it-works)
- [Project structure](#project-structure)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [Limits](#limits)
- [Data and citation](#data-and-citation)
- [Contributing](#contributing)
- [Licence](#licence)

</details>

## Roadmap

| Phase | What it adds | Status |
|:-:|---|---|
| 1 | Clean real roundabout data and measure driver behaviour | Built, in review |
| 2 | SUMO roundabout with drivers calibrated on that data | Built, in review |
| 3 | Articulated lorry model | Built |
| 4-5 | Multi-agent reinforcement learning and experiments | Phase 4 proof of life; Phase 5 fixed-policy experiment |
| 6 | Digital twin prototype driven by replayed data | Built, replay only |

## Results so far

From 15 hours of traffic, with about 14,500 vehicles entering two real roundabouts:

- **Car drivers behave alike at both sites.** The shortest gap they will accept (the *critical gap*) is about 3.9 seconds at each.
- **Long vehicles need more time,** about 5.4 seconds at the second site.
- **Lorries with trailers circulate more slowly,** at about 5.3 m/s against 7.4 m/s for cars at the first site.
- **The dataset's trailer records are not usable.** They are copies of the towing vehicle, so they say nothing about how a trailer moves.

![Gaps that drivers accepted and rejected, and the estimated critical gaps](docs/figures/gap_choices.png)

**The simulation matches traffic it has never seen.** It met every pass mark, all set before the first run:

| Average miss | Limit | Unseen recordings | Second roundabout |
|---|:-:|:-:|:-:|
| Critical gap, cars | 0.5 s | 0.01 s | 0.07 s |
| Entry time, cars | 15% | 0.2% | 12% |
| Approach speed, cars | 15% | 0.2% | 12% |
| Circulating speed, cars | 15% | 2% | 5% |

The second roundabout was simulated without retuning, and the match there is clearly weaker.

![Real and simulated entry times](docs/figures/entry_times.png)

The [data quality report](docs/data_quality.md) and [validation report](docs/validation.md) explain these results and how far each can be trusted.

**A shared-policy training run is now available.** Four lorries act in a small circular ring, with a PyTorch actor-critic and a Social Value Orientation reward.

The 2,000-step proof-of-life run had:

- 61 episodes
- 5.58 m/s mean speed
- 63 collision events
- no completed episodes

This run does not show that the policy is ready; it shows that collection,
PPO updates and reporting work. See the [MARL report](docs/marl.md).

```shell
uv run artictwin-marl train --steps 2000 --seed 20261226
```

**The tractor-semitrailer model is available.** It uses low-speed kinematic equations and can calculate a tractor radius, trailer lag and a swept-body envelope. It does not model tyre slip or certify a real vehicle.

```shell
uv run artictwin-vehicle report --steering 20
uv run artictwin-vehicle demo --steering 20 --output vehicle_demo.png
```

At 20 degrees of steering, the tractor rear-axle radius is about 10.44 m in the kinematic model. The semitrailer is not validated against openDD trailer positions.

## Getting started

### Requirements

| You need | Notes |
|---|---|
| [Git](https://git-scm.com/downloads) | To download the code |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Installs the right Python version and packages for you |
| About 3 GB of free disk space | For the data and packages |
| About 4 GB of free memory | For the full pipeline |

You do not need a graphics card or a data account. SUMO is installed for you by the next step.

### Install

```shell
git clone --branch dev https://github.com/auspicie/artictwin.git
cd artictwin
uv sync
```

### Check that it works

```shell
uv run pytest
```

All tests should pass. They use small made-up examples, so they do not need the data.

## Usage

### Prepare the data

```shell
uv run artictwin-data all
```

This downloads the data (about 0.3 GB), then runs every step. On a laptop with an Intel i5-1245U, the download took about 1.5 minutes and the rest about 1.5 minutes. Later runs reuse the download.

### Run the simulation

Prepare the data first, then watch one recording with the tuned drivers:

```shell
uv run artictwin-sim view
```

This opens SUMO's own window. Press the green arrow to start.

| Command | What it does | Time on the same laptop |
|---|---|---|
| `uv run artictwin-sim view` | Shows one recording in the SUMO window | - |
| `uv run artictwin-sim validate` | Tests the tuned drivers on all recordings, 10 times each | About 5 minutes |
| `uv run artictwin-sim figures` | Draws the validation charts | Under 2 minutes |
| `uv run artictwin-sim calibrate` | Tunes the drivers again and overwrites `configs/drivers.yaml` | About 30 minutes |
| `uv run artictwin-marl train --steps 2000 --seed 20261226` | Runs a short shared-policy PPO batch | Under 1 minute |
| `uv run artictwin-twin run` | Opens the replay-only Streamlit dashboard | - |
| `uv run artictwin-twin run` | Starts the replay-only Streamlit dashboard | - |

You do not need to calibrate: the tuned settings are already in the repository.

### Where to find the results

| Location | Contents |
|---|---|
| [`docs/data_quality.md`](docs/data_quality.md) | What the real data shows. Start here |
| [`docs/validation.md`](docs/validation.md) | How well the simulation matches it |
| [`docs/vehicle_model.md`](docs/vehicle_model.md) | Equations, assumptions and validation of the lorry model |
| [`docs/marl.md`](docs/marl.md) | Shared-policy PPO proof-of-life run |
| [`docs/experiments.md`](docs/experiments.md) | Five-seed fixed-policy experiment |
| [`docs/digital_twin.md`](docs/digital_twin.md) | Replay-only dashboard and latency |
| [`docs/marl.md`](docs/marl.md) | Shared-policy reinforcement learning, the run and its limits |
| [`docs/digital_twin.md`](docs/digital_twin.md) | Replay-only dashboard and its limits |
| [`results/`](results) | Every measurement, as JSON |
| [`docs/figures/`](docs/figures) | Charts |
| `data/` | Downloaded and cleaned data. Stays on your computer and is ignored by git |

The results are already in the repository, so you can read them without running anything. Running the pipeline should reproduce the same JSON files.

### Run one data step

```shell
uv run artictwin-data gaps
```

Each step uses the output of earlier ones, so run `all` once first.

| Step | What it does |
|---|---|
| `download` | Downloads the data and verifies it against known checksums |
| `load` | Converts it to tidy tables with units in the column names |
| `clean` | Removes false trailers and duplicates, and groups vehicles by type |
| `motion` | Excludes tracks that do not move like real vehicles |
| `split` | Checks that the calibration and test recordings have not changed |
| `passages` | Finds where and when each vehicle entered, circulated and left |
| `traffic` | Measures flows, routes, speeds and following distances |
| `gaps` | Measures the gaps drivers accepted and rejected |
| `figures` | Draws the charts |

### Use the results in Python

Save this as `example.py` in the project folder and run `uv run python example.py`:

```python
import json
from pathlib import Path

gaps = json.loads(Path("results/gaps.json").read_text(encoding="utf-8"))
cars = gaps["calibration"]["light"]
print(cars["critical_gap_mean_s"], cars["critical_gap_95_interval_s"])
# 3.86 [3.7, 4.05]
```

## How it works

```mermaid
flowchart LR
    A[openDD drone data] --> B[Load and clean]
    B --> C[Check movement]
    C --> D[Find entries,<br>exits and conflicts]
    D --> E[Flows, routes<br>and speeds]
    D --> F[Accepted and<br>rejected gaps]
    E --> G[Tune SUMO<br>drivers]
    F --> G
    G --> H[Validate on<br>unseen traffic]
    H --> I[Phase 3:<br>lorry model]
    style I stroke-dasharray: 5 5
```

Four choices help keep the results trustworthy:

- **Test data is locked away first.** Recordings were divided before any behaviour was measured, and the pipeline stops if the division changes.
- **Pass marks were set first.** They were committed before the first simulation was run.
- **A second roundabout is held back.** It shows whether the simulation works somewhere it was not calibrated.
- **Uncertainty is reported.** Critical gaps come with 95% intervals, and results from too few drivers are marked as not reliable.

| Data group | Site | Recordings | Purpose |
|---|---|:-:|---|
| `calibration` | `rdb7` | 40 | Tune the simulation |
| `test` | `rdb7` | 17 | Test it on unseen traffic |
| `transfer` | `rdb2` | 56 | Test it at a different roundabout |

The [measurement definitions](docs/measurements.md) describe each measurement and record the corrections made along the way.

## Project structure

```text
artictwin/
├── configs/             Data sources, data split, pass marks and tuned drivers
├── docs/                Report, definitions and charts
├── results/             Measurements as JSON
├── src/artictwin/
│   ├── data/            Phase 1: the data pipeline
│   ├── sim/             Phase 2: SUMO simulation
│   ├── vehicle/         Phase 3: kinematic lorry and trailer model
│   ├── marl/            Phase 4: PettingZoo environment and shared PPO
│   ├── metrics/         Phase 5: safety and efficiency measures (empty for now)
│   └── twin/            Phase 6: digital twin prototype (empty for now)
├── tests/               Automated tests
├── pyproject.toml       Project settings and dependencies
└── uv.lock              Exact package versions
```

## Development

Run these before committing. GitHub runs the same checks on every push to `dev` and `main`, and on pull requests.

```shell
uv run ruff format .
uv run ruff check .
uv run pytest
```

To add a package, use `uv add package-name`, which also updates `uv.lock`.

## Troubleshooting

<details>
<summary><b>"uv" is not recognised, or command not found</b></summary>
<br>

Close and reopen your terminal after installing uv. If you installed it with pip, use `python -m uv` in place of `uv`, for example `python -m uv sync`.

</details>

<details>
<summary><b>FileNotFoundError when running a single step</b></summary>
<br>

An earlier step has not been run yet. Run `uv run artictwin-data all` once.

</details>

<details>
<summary><b>Checksum mismatch during the download</b></summary>
<br>

The download was damaged or the publisher changed the file. Run the command again. If it keeps failing, please [open an issue](https://github.com/auspicie/artictwin/issues).

</details>

<details>
<summary><b>"The locked split does not match the data"</b></summary>
<br>

`configs/split.yaml` has been edited. Restore it with `git checkout configs/split.yaml`.

</details>

## Limits

- **No real trailer movement.** The data cannot show how trailers swing or cut in, so the lorry model will be checked against known geometry instead.
- **No crash predictions.** SUMO's drivers are built to avoid crashes, so having none proves nothing.
- **Few lorries.** Gap results for lorries with trailers are indicative only.
- **German roads.** Traffic circulates anticlockwise, and UK drivers may behave differently.
- **Research code.** It is not intended for controlling real vehicles.

## Data and citation

The traffic data is [openDD](https://l3pilot.eu/data/opendd.html), a drone dataset of seven German roundabouts, under the [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/) licence. That licence does not allow altered copies to be shared, so this repository contains only code, charts and summary results. If you use the data, please cite its authors:

> A. Breuer, J.-A. Termöhlen, S. Homoceanu and T. Fingscheidt, "openDD: A Large-Scale Roundabout Drone Dataset", *IEEE International Conference on Intelligent Transportation Systems (ITSC)*, 2020. [arXiv:2007.08463](https://arxiv.org/abs/2007.08463)

The planned approach to considerate driving builds on Social Value Orientation, as used in:

> L. Crosato, H. P. H. Shum, E. S. L. Ho and C. Wei, "Interaction-aware Decision-making for Automated Vehicles using Social Value Orientation", 2022. [arXiv:2207.05853](https://arxiv.org/abs/2207.05853)

## Contributing

This is a personal research project by [Samsudeen Bankole](https://github.com/auspicie). Questions, bug reports and suggestions are welcome: please [open an issue](https://github.com/auspicie/artictwin/issues).

## Licence

The code is released under the [MIT Licence](LICENSE). The openDD data has its own licence, described [above](#data-and-citation).
