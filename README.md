# ArticTwin

Multi-agent simulation of articulated lorries at roundabouts, using SUMO, PyTorch and real drone traffic data.

**Question:** does making autonomous lorries more considerate of other drivers improve safety at a roundabout, and what does it cost in delay?

> **Status: work in progress.** Phase 1 (data) is under way. The simulation, lorry model, reinforcement learning and digital twin prototype are not built yet.

## Roadmap

| Phase | Content | Status |
|---|---|---|
| 1 | Clean real roundabout data and measure driver behaviour | In progress |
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

## Licence

The code is released under the [MIT Licence](LICENSE). The traffic data has its own licence and is not included in this repository.