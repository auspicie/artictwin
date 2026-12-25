"""Turn the real vehicles of each recording into SUMO vehicles.

Each vehicle starts where and when the drone first saw it, and takes its real entry and exit.
Everything else, including its speed, is decided by the simulation.
"""

import numpy as np
import pandas as pd

from artictwin.data.geometry import load_roundabout
from artictwin.data.paths import INTERIM
from artictwin.sim.network import NEAR_M, site_paths, split_at

ARTICULATED_LENGTH_M = 16.5  # legal maximum for a tractor and semitrailer; openDD does not record it
PAUSE_S = 60.0  # empty road between recordings, which run one after another in one simulation


def position_along(path: np.ndarray, x: float, y: float) -> float:
    """Distance along a path of the point closest to (x, y)."""
    steps = np.diff(path, axis=0)
    size = np.hypot(*steps.T)
    share = np.clip(((np.array([x, y]) - path[:-1]) * steps).sum(axis=1) / size**2, 0, 1)
    nearest = path[:-1] + share[:, None] * steps
    i = int(np.argmin(np.hypot(*(nearest - (x, y)).T)))
    return float(size[:i].sum() + share[i] * size[i])


def make_demand(site_name: str, recordings: list[str]) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Vehicles to simulate, the time window of each recording, and a count of what was left out."""
    tracks = pd.read_parquet(
        INTERIM / f"{site_name}_checked.parquet",
        columns=["recording", "track_id", "frame", "time_s", "x_m", "y_m", "heading_rad"],
    )
    tracks = tracks[tracks["recording"].isin(recordings)].astype({"recording": str, "track_id": str})
    ends = tracks.groupby("recording")["time_s"].max().loc[recordings]
    windows = pd.DataFrame({"end_s": ends, "offset_s": (ends + PAUSE_S).cumsum().shift(fill_value=0.0)})

    vehicles = pd.read_parquet(INTERIM / f"{site_name}_vehicles.parquet")
    vehicles = vehicles[vehicles["recording"].isin(recordings)]
    used = vehicles[vehicles["entry_arm"].notna()].copy()
    left_out = vehicles.loc[vehicles["entry_arm"].isna(), "status"].value_counts()

    # A few vehicles were still inside when the recording stopped, so their exit is unknown.
    usual_exit = used.groupby("entry_arm")["exit_arm"].agg(lambda e: e.mode().iloc[0])
    unknown = used["exit_arm"].isna()
    used["exit_arm"] = used["exit_arm"].fillna(used["entry_arm"].map(usual_exit))

    first = tracks.sort_values("frame").drop_duplicates("track_id").set_index("track_id")
    used = used.join(first[["x_m", "y_m", "heading_rad"]], on="track_id")
    site, paths = load_roundabout(site_name), site_paths(site_name)
    x = used["x_m"] + np.cos(used["heading_rad"]) * used["length_m"] / 2 - site.centre[0]
    y = used["y_m"] + np.sin(used["heading_rad"]) * used["length_m"] / 2 - site.centre[1]
    rows = []
    for arm, px, py in zip(used["entry_arm"], x, y, strict=True):
        far, near = split_at(paths[f"in_{arm}"], site.give_way_radius_m + NEAR_M)
        start = position_along(np.vstack([far, near[1:]]), px, py)
        far_length = float(np.hypot(*np.diff(far, axis=0).T).sum())
        rows.append(("in", start) if start < far_length else ("near", start - far_length))
    used["depart_edge"], used["depart_pos_m"] = zip(*rows, strict=True)
    used["depart_s"] = used["start_s"] + used["recording"].map(windows["offset_s"])
    articulated = used["group"] == "lorry_with_trailer"
    used["sim_length_m"] = used["length_m"].where(~articulated, ARTICULATED_LENGTH_M)
    columns = [
        "recording", "track_id", "group", "cab_only", "length_m", "sim_length_m", "entry_arm", "exit_arm",
        "depart_s", "depart_edge", "depart_pos_m",
    ]  # fmt: skip
    summary = {
        "simulated": len(used),
        "exit_assumed": int(unknown.sum()),
        "left_out": {k: int(v) for k, v in left_out.items()},
    }
    return used[columns].sort_values("depart_s", ignore_index=True), windows, summary
