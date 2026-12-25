"""Tune the simulated drivers to the calibration recordings, and to nothing else.

Four settings are read directly from the data. The other ten are found with the cross-entropy method:
try a batch of random settings, keep the best few, and draw the next batch around them.

Two more, visibility_m and decel, are left at fixed values because changing them made little difference.
"""

import os
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from artictwin.data.geometry import load_roundabout
from artictwin.data.paths import CONFIGS, INTERIM
from artictwin.data.report import load, save
from artictwin.data.split import CALIBRATION_SITE, load_split
from artictwin.sim.demand import make_demand
from artictwin.sim.measure import real_behaviour, simulated_behaviour
from artictwin.sim.simulate import Drivers, simulate

FILE = CONFIGS / "drivers.yaml"
LOG = INTERIM / "sumo" / "calibration_log.parquet"

SEARCH = {  # lowest and highest value tried
    "near_mps": (7.0, 10.0),
    "ring_mps": (7.0, 9.0),
    "assertive_light": (0.2, 1.0),
    "assertive_long": (0.2, 1.0),
    "time_gap_light_s": (0.05, 1.5),
    "time_gap_long_s": (0.05, 2.5),
    "driver_spread": (0.0, 0.6),
    "following_s": (0.6, 1.6),
    "accel_light": (1.0, 4.0),
    "accel_long": (0.5, 2.5),
}
# How large a miss counts as one unit of error. Speeds and times are shares; the rest are absolute.
SCALES = {
    "upstream_speed_light": 0.05,
    "entry_speed_light": 0.05,
    "ring_speed_light": 0.05,
    "entry_time_light": 0.05,
    "headway_light": 0.05,
    "follow_up_light": 0.05,
    "upstream_speed_long": 0.10,
    "entry_speed_long": 0.10,
    "ring_speed_long": 0.10,
    "entry_time_long": 0.10,
}
ABSOLUTE_SCALES = {"critical_gap_light": 0.2, "critical_gap_long": 0.5, "stopped_share_light": 0.02}

GENERATIONS, BATCH, KEEP = 7, 24, 6
SEARCH_SEED, CHOICE_SEEDS = 101, (102, 103, 104)  # never used for validation
WORKERS = max(1, min(5, (os.cpu_count() or 2) // 2))


def error(simulated: dict[str, float], real: dict[str, float]) -> float:
    """Root mean square miss, in units of the scales above."""
    misses = [(simulated[k] / real[k] - 1) / scale for k, scale in SCALES.items()]
    misses += [(simulated[k] - real[k]) / scale for k, scale in ABSOLUTE_SCALES.items()]
    return float(np.sqrt(np.mean(np.square(np.nan_to_num(misses, nan=10.0)))))


def settings_from_data() -> Drivers:
    """Settings that can be read from the calibration recordings without any search."""
    traffic = load("traffic")["calibration"]
    ring, queue = traffic["ring_speed_mps"], traffic["queue_spacing_m"]
    light = ring["light"]
    return Drivers(
        speed_spread=round((light["p85"] - light["p15"]) / 2 / light["mean"], 3),
        large_rigid_speed=round(ring["large_rigid"]["mean"] / light["mean"], 3),
        articulated_speed=round(ring["lorry_with_trailer"]["mean"] / light["mean"], 3),
        queue_gap_m=queue["light"]["median"],
    )


_shared: dict = {}


def prepare() -> None:
    demand, windows, _ = make_demand(CALIBRATION_SITE, load_split()["calibration"])
    _shared.update(demand=demand, windows=windows, site=load_roundabout(CALIBRATION_SITE))


def trial(drivers: Drivers, seed: int) -> dict[str, float]:
    with tempfile.TemporaryDirectory() as folder:
        tracks, safety = simulate(
            CALIBRATION_SITE, _shared["demand"], _shared["windows"], drivers, seed, Path(folder)
        )
    return simulated_behaviour(tracks, _shared["windows"], _shared["site"]) | safety


def search(real: dict[str, float], base: Drivers, generations: int, batch: int) -> pd.DataFrame:
    names = list(SEARCH)
    low, high = np.array(list(SEARCH.values())).T
    rng = np.random.default_rng(SEARCH_SEED)
    mean, spread, rows = 0.5 * np.ones(len(names)), 0.35 * np.ones(len(names)), []
    with ProcessPoolExecutor(WORKERS, initializer=prepare) as pool:
        for generation in range(generations):
            points = rng.normal(mean, spread, (batch, len(names))).clip(0, 1)
            candidates = [
                replace(base, **dict(zip(names, map(float, low + p * (high - low)), strict=True)))
                for p in points
            ]
            measured = list(pool.map(trial, candidates, [SEARCH_SEED] * batch))
            errors = np.array([error(m, real) for m in measured])
            for c, m, e in zip(candidates, measured, errors, strict=True):
                rows.append(
                    {"generation": generation, "error": e, **asdict(c), **{f"m_{k}": v for k, v in m.items()}}
                )
            LOG.parent.mkdir(parents=True, exist_ok=True)
            pd.DataFrame(rows).to_parquet(LOG)
            best = points[np.argsort(errors)[:KEEP]]
            mean, spread = best.mean(axis=0), 0.7 * best.std(axis=0) + 0.3 * spread
            print(
                f"generation {generation + 1}: best {errors.min():.2f}, median {np.median(errors):.2f}",
                flush=True,
            )

        # The best single trial may have been lucky, so the leaders are compared again on new seeds.
        log = pd.DataFrame(rows)
        leaders = log.nsmallest(5, "error")[list(asdict(base))].to_dict("records")
        centre = dict(zip(names, map(float, low + mean * (high - low)), strict=True))
        finalists = [Drivers(**row) for row in leaders] + [replace(base, **centre)]
        jobs = [(d, s) for d in finalists for s in CHOICE_SEEDS]
        measured = list(pool.map(trial, *zip(*jobs, strict=True)))
    table = pd.DataFrame([asdict(d) | m for (d, _), m in zip(jobs, measured, strict=True)])
    table["error"] = [error(m, real) for m in measured]
    return table


def run(generations: int = GENERATIONS, batch: int = BATCH) -> None:
    real = real_behaviour(CALIBRATION_SITE, load_split()["calibration"])
    base = settings_from_data()
    table = search(real, base, generations, batch)
    settings = list(asdict(base))
    averages = table.groupby(settings, as_index=False).mean()
    winner = averages.loc[averages["error"].idxmin()]
    chosen = {k: round(float(winner[k]), 3) for k in settings}
    header = (
        "# Calibrated driver settings. Made by: uv run artictwin-sim calibrate\n"
        "# Only the calibration recordings were used.\n"
    )
    FILE.write_text(header + yaml.safe_dump(chosen, sort_keys=False), encoding="utf-8", newline="\n")
    save(
        "calibration",
        {
            "error": round(float(winner["error"]), 3),
            "trials": generations * batch,
            "measures": {
                k: {"real": round(v, 3), "simulated": round(float(winner[k]), 3)} for k, v in real.items()
            },
            "collisions": float(winner["collisions"]),
        },
    )
    print(chosen, f"error {winner['error']:.2f}")


def load_drivers() -> Drivers:
    return Drivers(**yaml.safe_load(FILE.read_text(encoding="utf-8")))
