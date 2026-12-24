"""Charts for the data quality report.

The openDD aerial images are left out on purpose: the CC BY-ND licence does not allow altered copies.
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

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


def run() -> None:
    site_layouts()
    print("figures saved")
