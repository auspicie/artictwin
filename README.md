# ArticTwin

Multi-agent simulation of articulated lorries at roundabouts, using SUMO, PyTorch and real drone traffic data.

**Question:** does making autonomous lorries more considerate of other drivers improve safety at a roundabout, and what does it cost in delay?

> **Status: work in progress.** Phase 1 (data) is complete, pending review. The simulation, lorry model, reinforcement learning and digital twin prototype are not built yet.

## Roadmap

| Phase | Content | Status |
|---|---|---|
| 1 | Clean real roundabout data and measure driver behaviour | In review |
| 2 | SUMO roundabout with calibrated drivers | Planned |
| 3 | Articulated lorry model | Planned |
| 4-5 | Multi-agent reinforcement learning and experiments | Planned |
| 6 | Digital twin prototype driven by replayed data | Planned |

## Install

You need [uv](https://docs.astral.sh/uv/). It installs the right Python version and the exact package versions in `uv.lock`.

```
uv sync
```

Check that it works:

```
uv run pytest
```

If your terminal cannot find `uv`, use `python -m uv` instead.

## Data

Download the data (about 0.3 GB) into `data/raw/`, which git ignores:

```
uv run artictwin-data download
```

This project uses [openDD](https://l3pilot.eu/data/opendd.html), a drone dataset of seven German roundabouts, under the [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/) licence. Neither the data nor cleaned copies of it are published here.

> A. Breuer, J.-A. Termöhlen, S. Homoceanu and T. Fingscheidt, "openDD: A Large-Scale Roundabout Drone Dataset", Proceedings of the International Conference on Intelligent Transportation Systems (ITSC), 2020. [arXiv:2007.08463](https://arxiv.org/abs/2007.08463)

## Phase 1 results

Rebuild everything from the raw data with one command:

```
uv run artictwin-data all
```

- 15 hours of traffic at two real roundabouts, with about 14,500 vehicles entering them.
- The dataset's trailer records turned out to be copies of the towing vehicle, so they cannot be used to study how trailers move. See the [data quality report](docs/data_quality.md).
- Car drivers have a critical gap of about 3.9 s at both sites. Long vehicles need about 5.4 s at the second site.

![Accepted and rejected gaps](docs/figures/gap_choices.png)

| Document | Content |
|---|---|
| [Data quality report](docs/data_quality.md) | What the data can and cannot support |
| [Measurement definitions](docs/measurements.md) | How everything is defined |
| [results/](results) | All measurements as JSON |

## Licence

The code is released under the [MIT Licence](LICENSE). The traffic data has its own licence and is not included in this repository.