"""Charts for the validation report."""

import tempfile
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from artictwin.data import report
from artictwin.data.figures import save
from artictwin.data.geometry import load_roundabout
from artictwin.data.passages import describe_site
from artictwin.data.paths import INTERIM
from artictwin.data.split import load_split
from artictwin.sim.calibrate import load_drivers
from artictwin.sim.demand import make_demand
from artictwin.sim.simulate import simulate
from artictwin.sim.validate import site_of

NAMES = {
    "upstream_speed_light": "Approach speed, cars",
    "upstream_speed_long": "Approach speed, long vehicles",
    "ring_speed_light": "Circulating speed, cars",
    "ring_speed_long": "Circulating speed, long vehicles",
    "critical_gap_light": "Critical gap, cars",
    "entry_time_light": "Entry time, cars",
}
TITLES = {
    "calibration": "Calibration (used for tuning)",
    "test": "Test (unseen recordings)",
    "transfer": "Transfer (second roundabout)",
}


def checks() -> None:
    """How far each check is from reality, as a share of what was allowed."""
    results = report.load("validation")
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2), sharey=True, layout="constrained")
    for ax, (group, title) in zip(axes, TITLES.items(), strict=True):
        found = results[group]["checks"]
        flows = [c for k, c in found.items() if k.startswith("flow_")]
        rows = {"Vehicles entering (worst entry)": max(flows, key=lambda c: abs(c["miss"]))}
        rows |= {label: found[key] for key, label in NAMES.items()}
        for y, c in enumerate(rows.values()):
            colour = "#3A9D5D" if c["passed"] else "#C8323C"
            ax.barh(y, c["miss"] / c["limit"], color=colour, height=0.6)
        ax.axvspan(-1, 1, color="#EEEEEE", zorder=0)
        ax.axvline(0, color="black", lw=0.8)
        ax.set(
            title=title,
            xlabel="Miss, as a share of the limit",
            yticks=range(len(rows)),
            yticklabels=list(rows),
        )
        reach = max(1.5, *(1.1 * abs(c["miss"] / c["limit"]) for c in rows.values()))
        ax.set_xlim(-reach, reach)
    axes[0].invert_yaxis()
    save(fig, "validation_checks")


def entry_times() -> None:
    """Spread of entry times, which averages can hide. One simulation of each unseen group."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), sharey=True, layout="constrained")
    for ax, group in zip(axes, ("test", "transfer"), strict=True):
        site_name, recordings = site_of(group), load_split()[group]
        demand, windows, _ = make_demand(site_name, recordings)
        with tempfile.TemporaryDirectory() as folder:
            tracks, _ = simulate(site_name, demand, windows, load_drivers(), 1, Path(folder))
        centred = load_roundabout(site_name).at_origin()
        real = pd.read_parquet(INTERIM / f"{site_name}_vehicles.parquet")
        real = real[real["recording"].isin(recordings)]
        for name, v, colour in (
            ("Real", real, "black"),
            ("Simulated", describe_site(tracks, centred)[0], "#C8323C"),
        ):
            v = v[v["group"] == "light"]
            times = np.sort((v["merge_s"] - v["upstream_front_s"]).dropna())
            ax.plot(times, 100 * np.arange(1, len(times) + 1) / len(times), color=colour, label=name)
        ax.set(title=TITLES[group], xlabel="Entry time of cars and vans (s)", xlim=(0, 15))
    axes[0].set_ylabel("Share of vehicles (%)")
    axes[1].legend(frameon=False, loc="lower right")
    save(fig, "entry_times")


def run() -> None:
    checks()
    entry_times()
    print("figures saved")
