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

## Licence

The code is released under the [MIT Licence](LICENSE). The traffic data has its own licence and is not included in this repository.