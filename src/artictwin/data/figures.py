"""Charts for the data quality report.

The openDD aerial images are left out on purpose: the CC BY-ND licence does not allow altered copies.
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from artictwin.data import report
from artictwin.data.geometry import read_lanes, read_map
from artictwin.data.load import sites
from artictwin.data.paths import FIGURES, INTERIM

COLOURS = {"light": "#4C9BE8", "large_rigid": "#F2A541", "lorry_with_trailer": "#C8323C"}
NAMES = {
    "light": "Cars and vans",
    "large_rigid": "Large rigid vehicles and buses",
    "lorry_with_trailer": "Lorries with trailers",
}
SAMPLE_TRACKS = {"light": 150, "large_rigid": 40, "lorry_with_trailer": 40}


def save(fig, name: str) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"{name}.png", dpi=110, bbox_inches="tight", metadata={"Software": None})
    plt.close(fig)


def site_layouts() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 6.5))
    for ax, site in zip(axes, sites(), strict=True):
        df = pd.read_parquet(INTERIM / f"{site}_checked.parquet", columns=["track_id", "group", "x_m", "y_m"])
        lanes = read_lanes(read_map(site))
        origin = np.vstack([lane.points for lane in lanes.values()]).mean(axis=0)
        tracks = df.drop_duplicates("track_id")
        for group, count in SAMPLE_TRACKS.items():
            chosen = (
                tracks.loc[tracks["group"] == group, "track_id"].astype(str).sample(count, random_state=1)
            )
            paths = df[df["track_id"].isin(set(chosen))]
            for _, path in paths.groupby("track_id", observed=True):
                ax.plot(
                    path["x_m"] - origin[0], path["y_m"] - origin[1], color=COLOURS[group], lw=0.6, alpha=0.6
                )
        for lane in lanes.values():
            ax.plot(*(lane.points - origin).T, color="black", lw=1)
        ax.set(title=site, xlabel="East (m)", ylabel="North (m)", aspect="equal")
    handles = [plt.Line2D([], [], color=COLOURS[g], label=NAMES[g]) for g in COLOURS]
    handles.append(plt.Line2D([], [], color="black", label="Lane centre (openDD map)"))
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.03))
    save(fig, "site_layouts")


def lorry_lengths() -> None:
    """Recorded length of lorries and buses, split by whether openDD links them to a trailer."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6), sharey=True)
    bins = np.arange(0, 14.5, 0.5)
    for ax, site in zip(axes, sites(), strict=True):
        df = pd.read_parquet(
            INTERIM / f"{site}_clean.parquet", columns=["track_id", "group", "label", "length_m"]
        )
        lorries = df[df["label"].isin(["Heavy Vehicle", "Bus"])].drop_duplicates("track_id")
        for group in ("large_rigid", "lorry_with_trailer"):
            lengths = lorries.loc[lorries["group"] == group, "length_m"]
            ax.hist(lengths, bins, color=COLOURS[group], alpha=0.75, label=NAMES[group])
        ax.set(title=site, xlabel="Recorded length (m)")
    axes[0].set_ylabel("Vehicles")
    axes[1].legend(frameon=False)
    save(fig, "lorry_lengths")


def speeds() -> None:
    """Median and 15th to 85th percentile speed at three places, calibration data only."""
    traffic = report.load("traffic")["calibration"]
    places = {
        "upstream_speed_mps": "10 m before\nthe line",
        "entry_speed_mps": "At the\ngive-way line",
        "ring_speed_mps": "Circulating",
    }
    fig, ax = plt.subplots(figsize=(7, 3.8))
    for i, group in enumerate(COLOURS):
        for x, place in enumerate(places):
            s = traffic[place][group]
            error = [[s["median"] - s["p15"]], [s["p85"] - s["median"]]]
            label = NAMES[group] if x == 0 else None
            ax.errorbar(
                x + 0.15 * (i - 1), s["median"], error, fmt="o", color=COLOURS[group], capsize=3, label=label
            )
    ax.set_xticks(range(3), places.values())
    ax.set(ylabel="Speed (m/s)", ylim=(0, None))
    ax.legend(frameon=False, loc="center left", bbox_to_anchor=(1, 0.5))
    save(fig, "speeds")


def gap_choices() -> None:
    """Rejected and accepted gaps, and the estimated critical gap for each data group."""
    fig, (left, right) = plt.subplots(1, 2, figsize=(14, 4.2), layout="constrained")
    gaps = pd.read_parquet(INTERIM / "calibration_gaps.parquet")
    cars = gaps[(gaps["group"] == "light") & gaps["first_in_gap"] & ~gaps["accepted_behind_trailer"]]
    bins = np.arange(0, 15.5, 0.5)
    left.hist(cars["longest_rejected_s"].dropna(), bins, color="#C8323C", alpha=0.7, label="Longest rejected")
    left.hist(cars["accepted_s"].dropna(), bins, color="#3A9D5D", alpha=0.6, label="Accepted (under 15 s)")
    left.set(title="Cars and vans, calibration data", xlabel="Gap (s)", ylabel="Drivers")
    left.legend(frameon=False)

    results = report.load("gaps")
    groups = {
        "light": "Cars and vans",
        "all_long_vehicles": "All long vehicles",
        "lorry_with_trailer": "Lorries with trailers",
    }
    labels, y = [], 0
    for group, name in groups.items():
        for data in results:
            r = results[data][group]
            if "critical_gap_mean_s" not in r:
                continue
            low, high = r["critical_gap_95_interval_s"]
            mean = r["critical_gap_mean_s"]
            style = (
                {"color": "#1F3864", "mfc": "#1F3864"}
                if r["reliable"]
                else {"color": "#999999", "mfc": "white"}
            )
            right.errorbar(mean, y, xerr=[[mean - low], [high - mean]], fmt="o", capsize=3, **style)
            labels.append(f"{name}, {data} ({r['drivers_who_rejected']})")
            y += 1
    right.set_yticks(range(y), labels)
    right.invert_yaxis()
    right.set(title="Critical gap, 95% interval (grey: too few drivers)", xlabel="Seconds")
    save(fig, "gap_choices")


def run() -> None:
    site_layouts()
    lorry_lengths()
    speeds()
    gap_choices()
    print("figures saved")
